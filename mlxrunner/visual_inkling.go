package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"strings"

	"github.com/ollama/ollama/api"
	"github.com/ollama/ollama/llm"
	"github.com/ollama/ollama/model/parsers"
	"github.com/ollama/ollama/model/renderers"
	"github.com/ollama/ollama/types/model"
)

const inklingVisualKind = "inkling2"

func inklingVisualProvider(engine http.Handler) visualProvider {
	return visualProvider{kind: inklingVisualKind, generate: inklingVision{engine}.generate}
}

type inklingVision struct{ engine http.Handler }

func (in visualInput) renderInkling() (CompletionRequest, parsers.Parser, error) {
	t := in.turn
	var empty CompletionRequest
	// Optional extra work inside the original cancellable request. No
	// resampling, forcing an answer or changing the prompt at the boundary.
	if t.Headroom < 0 || t.Headroom > 384 || (t.Headroom != 0 && (t.Budget != 512 || t.Allowance != 0 || t.Measure || (t.Effort != "minimal" && t.Effort != "low"))) {
		return empty, nil, errors.New("invalid visual headroom")
	}
	if !t.validAllowance() {
		return empty, nil, errors.New("invalid visual allowance")
	}
	if t.Partition != "" && t.Partition != "before" && t.Partition != "both" && !(t.Partition == "history" && t.Depth > 0) && !(t.Partition == "grouped" && t.Depth > 0 && t.Changes > 0) {
		return empty, nil, errors.New("invalid cache boundaries")
	}
	// Keep user text in a separate message with no attachment. A literal
	// [img-0] in user text can never acquire an attachment offset.
	thought := &api.ThinkValue{Value: t.Effort}
	fine := fineVisualEffort(t.Effort)
	if fine {
		thought.Value = "minimal"
	}
	messages, observations := in.messages, in.observations
	rendered, offsets, err := renderers.RenderInkling2WithImages(messages, nil, thought)
	if err != nil || len(offsets) != len(observations) {
		return empty, nil, errors.New("unsupported visual template")
	}
	if fine {
		rendered, err = renderFineVisualEffort(rendered, offsets, t.Effort)
		if err != nil {
			return empty, nil, err
		}
	}
	media := make([]llm.MediaData, len(observations))
	for i, observation := range observations {
		if len(offsets[i]) != 1 {
			return empty, nil, errors.New("missing image offset")
		}
		media[i] = llm.MediaData{ID: i, Kind: llm.MediaKindImage, Data: observation.jpeg, TagOffsets: offsets[i]}
	}
	p := parsers.ParserForName(t.Kind)
	p.Init(nil, nil, thought)
	provider, ok := p.(interface {
		StructuredOutputFrames(string) *model.StructuredOutputFrames
	})
	if !ok {
		return empty, nil, errors.New("missing structured output support")
	}
	schema := json.RawMessage(`{"type":"object","properties":{"` + t.Field + `":{"type":"string"}},"required":["` + t.Field + `"],"additionalProperties":false}`)
	frames := provider.StructuredOutputFrames(rendered)
	grammar := requestGrammar(llm.CompletionRequest{Format: schema, FormatFrames: frames, ThinkingClose: p.ThinkingClose()})
	opts := api.DefaultOptions()
	opts.NumPredict = t.Budget + t.Headroom
	opts.Temperature = 0
	opts.RepeatPenalty = 1
	return CompletionRequest{Prompt: rendered, Format: grammar, Options: opts, Media: media}, p, nil
}

func (iv inklingVision) generate(parent context.Context, in visualInput, progress func(int) error) (visualGeneration, error) {
	t, past := in.turn, in.turn.history
	prompt, parser, err := in.renderInkling()
	if err != nil {
		return visualGeneration{}, errInvalidVisualInput
	}
	data, err := json.Marshal(prompt)
	if err != nil {
		return visualGeneration{}, errInvalidVisualInput
	}
	ctx := parent
	if t.Allowance != 0 {
		ctx = context.WithValue(ctx, visualAllowanceKey{}, t.Allowance)
	}
	if t.Measure {
		ctx = context.WithValue(ctx, visualCostKey{}, make(chan visualCost, 1))
	}
	switch t.Partition {
	case "grouped":
		ctx = context.WithValue(ctx, visualGroupsKey{}, observationGroups(past, t.earlier))
	case "history":
		// Private, measured ends from earlier published observations;
		// never use offsets from a wire header or raw user input.
		ctx = context.WithValue(ctx, historyEndsKey{}, journalEnds(past))
	case "before":
		ctx = context.WithValue(ctx, visualPartitionKey{}, visualBefore)
	case "both":
		ctx = context.WithValue(ctx, visualPartitionKey{}, visualBoth)
	}
	job, err := http.NewRequestWithContext(ctx, http.MethodPost, "/v1/completions", bytes.NewReader(data))
	if err != nil {
		return visualGeneration{}, err
	}
	job.Header.Set("Content-Type", "application/json")
	reply := &turnRelay{ctx: ctx, header: make(http.Header), parser: parser, headroom: t.Headroom, progress: progress}
	iv.engine.ServeHTTP(reply, job)
	if ctx.Err() != nil {
		return visualGeneration{}, ctx.Err()
	}
	if reply.failed || !reply.done || len(reply.buf) > 0 {
		return visualGeneration{}, errors.New("incomplete generation")
	}
	return reply.result, nil
}

type turnRelay struct {
	headroom     int
	progress     func(int) error
	result       visualGeneration
	ctx          context.Context
	header       http.Header
	parser       parsers.Parser
	buf          []byte
	body         strings.Builder
	step, chunks int
	done, failed bool
}

func (r *turnRelay) Header() http.Header { return r.header }
func (r *turnRelay) Flush()              {}
func (r *turnRelay) WriteHeader(code int) {
	if code != http.StatusOK {
		r.failed = true
	}
}

func (r *turnRelay) Write(b []byte) (int, error) {
	if err := r.ctx.Err(); err != nil {
		return 0, err
	}
	if r.failed || len(r.buf)+len(b) > 1<<20 {
		r.failed = true
		return 0, errors.New("completion unavailable")
	}
	r.buf = append(r.buf, b...)
	for {
		i := bytes.IndexByte(r.buf, '\n')
		if i < 0 {
			return len(b), nil
		}
		var part CompletionResponse
		if json.Unmarshal(r.buf[:i], &part) != nil || !r.advance(part) {
			r.failed = true
			return 0, errors.New("incomplete visual completion")
		}
		r.buf = r.buf[i+1:]
	}
}

// Emit counts while the runner works, never intermediate strings, token
// IDs, reasoning, diagnostic fragments or log probabilities. The official
// parser, rather than marker matching on the client, identifies final text.
func (r *turnRelay) advance(part CompletionResponse) bool {
	if r.done || part.Error != nil || r.chunks > 1024 {
		return false
	}
	content, _, calls, err := r.parser.Add(part.Content, part.Done)
	if err != nil || len(calls) != 0 || len(content)+r.body.Len() > 65536 {
		return false
	}
	r.body.WriteString(content)
	if !part.Done {
		r.chunks++
		// Leave one slot for the final result in a 40-part client. In an
		// extended turn keep the original cadence through chunk 512, then
		// at most six extra updates. Cancellation runs independently.
		progressDue := r.chunks == 1 || (r.chunks%16 == 0 && r.step < 36)
		if r.headroom > 0 && r.chunks > 512 {
			progressDue = r.chunks%64 == 0 && r.step < 39
		}
		if progressDue {
			if r.progress(r.chunks) != nil {
				return false
			}
			r.step++
		}
		return true
	}
	if part.DoneReason != 0 && part.DoneReason != 1 {
		return false
	}
	r.done = true
	r.result = visualGeneration{body: r.body.String(), truncated: part.DoneReason == 1, chunks: r.chunks, tokens: part.PromptEvalCount, generated: part.EvalCount, cached: part.PromptEvalCachedCount, eval: part.EvalDuration, prefill: part.PromptEvalDuration}
	if costs, ok := r.ctx.Value(visualCostKey{}).(chan visualCost); ok {
		select {
		case report := <-costs:
			r.result.work = &report
		default:
			return false
		}
	}
	return true
}
