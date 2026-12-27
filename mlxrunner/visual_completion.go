package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"

	"github.com/ollama/ollama/api"
	"github.com/ollama/ollama/llm"
	"github.com/ollama/ollama/model/parsers"
	"github.com/ollama/ollama/model/renderers"
	"github.com/ollama/ollama/types/model"
)

// A connection with the same observation and replacement protocol, but
// backed by the runner's existing sampler instead of single-step scoring.
// No client-selected URL, commands, tools, free-form grammar or candidate
// list. Only a named string field; its value belongs entirely to the model.
type visualTurn struct {
	Headroom  int    `json:"headroom,omitempty"`
	Allowance int    `json:"allowance,omitempty"`
	Scope     string `json:"scope,omitempty"`
	After     uint64 `json:"after,omitempty"`
	Depth     uint8  `json:"depth,omitempty"`
	Anchor    bool   `json:"anchor,omitempty"`
	Measure   bool   `json:"measure,omitempty"`
	Changes   uint8  `json:"changes,omitempty"`
	earlier   visualChanges
	history   []visualRecord
	Partition string `json:"partition,omitempty"`
	Kind      string `json:"kind"`
	System    string `json:"system"`
	Text      string `json:"text"`
	Field     string `json:"field"`
	Effort    string `json:"effort"`
	Budget    int    `json:"budget"`
}

var turnField = regexp.MustCompile(`^[a-z][a-z0-9_]{0,31}$`)

func (t visualTurn) render(v visualObservation) (CompletionRequest, parsers.Parser, error) {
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
	if v.id == 0 || len(v.jpeg) == 0 || t.Kind != "inkling2" || t.Budget < 1 || t.Budget > 512 ||
		len(t.System) > 8192 || len(t.Text) == 0 || len(t.Text) > 32768 ||
		strings.Contains(t.System, "<|") || strings.Contains(t.Text, "<|") || !turnField.MatchString(t.Field) {
		return empty, nil, errors.New("invalid visual turn")
	}
	// Keep user text in a separate message with no attachment. A literal
	// [img-0] in user text can never acquire an attachment offset.
	thought := &api.ThinkValue{Value: t.Effort}
	fine := fineVisualEffort(t.Effort)
	if fine {
		thought.Value = "minimal"
	}
	messages, observations, err := t.messages(v)
	if err != nil {
		return empty, nil, err
	}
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

func visualComplete(engine http.Handler) http.HandlerFunc {
	return func(w http.ResponseWriter, req *http.Request) {
		v, ok := req.Context().Value(visualFrameKey{}).(visualObservation)
		dec := json.NewDecoder(http.MaxBytesReader(w, req.Body, 256<<10))
		dec.DisallowUnknownFields()
		var t visualTurn
		if !ok || dec.Decode(&t) != nil || dec.Decode(new(any)) != io.EOF {
			http.Error(w, "missing observation or turn", http.StatusBadRequest)
			return
		}
		journal, enabled := req.Context().Value(visualHistoryKey{}).(visualJournal)
		past, match := journal.recall(t, v)
		if !match || (t.Depth > 0 && !enabled) {
			http.Error(w, "unconfirmed history", http.StatusConflict)
			return
		}
		t.history = past
		t.earlier, _ = req.Context().Value(visualChangesKey{}).(visualChanges)
		prompt, parser, err := t.render(v)
		if err != nil {
			http.Error(w, "invalid turn", http.StatusBadRequest)
			return
		}
		data, err := json.Marshal(prompt)
		if err != nil {
			http.Error(w, "invalid completion", http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithCancel(req.Context())
		defer cancel()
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
			http.Error(w, "invalid request", http.StatusInternalServerError)
			return
		}
		job.Header.Set("Content-Type", "application/json")
		w.Header().Set("Content-Type", "application/x-ndjson")
		reply := &turnRelay{ctx: ctx, header: make(http.Header), out: w, parser: parser, field: t.Field, begin: time.Now()}
		reply.headroom = t.Headroom
		if t.Changes > 0 {
			reply.changes = t.earlier.frames()
			if len(past) > 0 {
				reply.earlier = make([]uint64, 0, len(past)*maxVisualChanges)
				for _, record := range past {
					reply.earlier = append(reply.earlier, record.changes.frames()...)
				}
			}
		}
		if t.Depth > 0 {
			reply.memory = make([][2]uint64, 0, len(past))
			for _, item := range past {
				reply.memory = append(reply.memory, [2]uint64{item.id, item.observation.id})
			}
			if t.Partition == "history" || t.Partition == "grouped" {
				reply.ends = journalEnds(past)
			}
			if t.Partition == "grouped" && len(past) > 0 {
				reply.groups = observationGroups(past, t.earlier).width
			}
		}
		engine.ServeHTTP(reply, job)
		// No synthesized terminal on EOF, cancellation, truncation or bad
		// framing. Once streaming has begun, no raw errors are forwarded.
		if ctx.Err() != nil {
			return
		}
		if reply.failed || !reply.done || len(reply.buf) > 0 || len(reply.final) == 0 {
			if reply.step == 0 {
				http.Error(w, "incomplete generation", http.StatusBadGateway)
			}
			return
		}
		_, _ = w.Write(reply.final)
	}
}

type turnRelay struct {
	headroom     int
	groups       [maxVisualHistory + 1]uint8
	earlier      []uint64
	changes      []uint64
	ends         historyEnds
	memory       [][2]uint64
	ctx          context.Context
	header       http.Header
	out          http.ResponseWriter
	parser       parsers.Parser
	field        string
	begin        time.Time
	buf          []byte
	body         strings.Builder
	step, chunks int
	done, failed bool
	final        []byte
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
			progress := map[string]any{"step": r.step, "finish": "", "eos": false, "chunks": r.chunks, "elapsed_us": time.Since(r.begin).Microseconds()}
			if json.NewEncoder(r.out).Encode(progress) != nil {
				return false
			}
			r.step++
		}
		return true
	}
	r.done = true
	final := map[string]any{"step": r.step, "eos": false, "finish": "length", "chunks": r.chunks, "elapsed_us": time.Since(r.begin).Microseconds(), "eval_count": part.EvalCount, "cached": part.PromptEvalCachedCount, "tokens": part.PromptEvalCount, "eval_us": part.EvalDuration.Microseconds(), "prefill_us": part.PromptEvalDuration.Microseconds()}
	if r.changes != nil {
		final["changes"] = r.changes
	}
	if r.earlier != nil {
		final["earlier"] = r.earlier
	}
	if r.headroom > 0 {
		if part.EvalCount > 512+r.headroom || part.EvalCount < 0 {
			return false
		}
		final["headroom"] = r.headroom
	}
	if r.memory != nil {
		final["memory"] = r.memory
		if r.groups[0] != 0 {
			final["view_groups"] = r.groups
		}
		if r.ends[0] != 0 {
			final["history_ends"] = r.ends
		}
	}
	if costs, ok := r.ctx.Value(visualCostKey{}).(chan visualCost); ok {
		select {
		case report := <-costs:
			final["work"] = report
		default:
			return false
		}
	}
	if part.DoneReason == 0 {
		p := json.NewDecoder(strings.NewReader(r.body.String()))
		if open, e := p.Token(); e != nil || open != json.Delim('{') {
			return false
		}
		if name, e := p.Token(); e != nil || name != r.field {
			return false
		}
		var value *string
		if p.Decode(&value) != nil || value == nil || p.More() {
			return false
		}
		if close, e := p.Token(); e != nil || close != json.Delim('}') || p.Decode(new(any)) != io.EOF {
			return false
		}
		final["message"] = *value
		final["finish"] = "eos"
		final["eos"] = true
	} else if part.DoneReason != 1 {
		return false
	}
	payload, err := json.Marshal(final)
	if err != nil {
		return false
	}
	r.final = append(payload, '\n')
	return true
}
