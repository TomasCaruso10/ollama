package mlxrunner

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"

	"github.com/ollama/ollama/api"
)

// A structured turn on the duplex observation and replacement protocol.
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

// A provider is bound by the runner, never selected by a user turn.
// The session owns cancellation, frame order, history and public output.
// Inference consumes a read-only snapshot and may report counts, not text.
type visualProvider struct {
	kind     string
	generate func(context.Context, visualInput, func(int) error) (visualGeneration, error)
}

func (p visualProvider) session() http.HandlerFunc {
	return visualSessionFor(p.kind, p)
}

type visualInput struct {
	turn         visualTurn
	messages     []api.Message
	observations []visualObservation
}

// Only the requested JSON object may cross the publication fence. The zero
// value is not a successful generation. A truncated answer has no message.
type visualGeneration struct {
	body                      string
	truncated                 bool
	chunks, tokens, generated int
	cached                    *int
	eval, prefill             time.Duration
	work                      *visualCost
	remote                    *visualRemote
}

// Public transport receipts only. No provider IDs, tokens or prompt content.
type visualRemote struct {
	Provider    string `json:"provider"`
	Reused      bool   `json:"reused"`
	Incremental bool   `json:"incremental"`
	Images      int    `json:"images"`
}

var errInvalidVisualInput = errors.New("invalid visual input")

func (t visualTurn) input(kind string, v visualObservation) (visualInput, error) {
	if kind == "" || t.Kind != kind || v.id == 0 || len(v.jpeg) == 0 || t.Budget < 1 || t.Budget > 512 ||
		len(t.System) > 8192 || len(t.Text) == 0 || len(t.Text) > 32768 ||
		strings.Contains(t.System, "<|") || strings.Contains(t.Text, "<|") || !turnField.MatchString(t.Field) {
		return visualInput{}, errInvalidVisualInput
	}
	messages, observations, err := t.messages(v)
	if err != nil {
		return visualInput{}, errInvalidVisualInput
	}
	return visualInput{turn: t, messages: messages, observations: observations}, nil
}

func (p visualProvider) ServeHTTP(w http.ResponseWriter, req *http.Request) {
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
	in, err := t.input(p.kind, v)
	if err != nil || p.generate == nil {
		http.Error(w, "invalid turn", http.StatusBadRequest)
		return
	}
	ctx, cancel := context.WithCancel(req.Context())
	defer cancel()
	w.Header().Set("Content-Type", "application/x-ndjson")
	begin := time.Now()
	step := 0
	progress := func(chunks int) error {
		if ctx.Err() != nil {
			return ctx.Err()
		}
		if step >= 39 || chunks < 1 {
			cancel()
			return errors.New("invalid progress")
		}
		update := map[string]any{"step": step, "finish": "", "eos": false, "chunks": chunks, "elapsed_us": time.Since(begin).Microseconds()}
		if err := json.NewEncoder(w).Encode(update); err != nil {
			cancel()
			return err
		}
		step++
		return nil
	}
	result, err := p.generate(ctx, in, progress)
	if ctx.Err() != nil {
		return
	}
	if errors.Is(err, errInvalidVisualInput) && step == 0 {
		http.Error(w, "invalid turn", http.StatusBadRequest)
		return
	}
	if err == nil {
		if payload, ok := t.final(result, step, time.Since(begin)); ok {
			_, _ = w.Write(payload)
			return
		}
	}
	// No synthesized terminal after partial output or a backend failure.
	if step == 0 {
		http.Error(w, "incomplete generation", http.StatusBadGateway)
	}
}

func (t visualTurn) final(g visualGeneration, step int, elapsed time.Duration) ([]byte, bool) {
	if len(g.body) > 65536 || (t.Measure && g.work == nil) {
		return nil, false
	}
	final := map[string]any{"step": step, "eos": false, "finish": "length", "chunks": g.chunks, "elapsed_us": elapsed.Microseconds(), "eval_count": g.generated, "cached": g.cached, "tokens": g.tokens, "eval_us": g.eval.Microseconds(), "prefill_us": g.prefill.Microseconds()}
	if g.remote != nil {
		final["remote"] = g.remote
		// Network elapsed time is not a local prefill or decode measurement.
		delete(final, "eval_us")
		delete(final, "prefill_us")
	}
	if t.Measure {
		final["work"] = *g.work
	}
	if t.Headroom > 0 {
		if g.generated > 512+t.Headroom || g.generated < 0 {
			return nil, false
		}
		final["headroom"] = t.Headroom
	}
	past := t.history
	if t.Changes > 0 {
		final["changes"] = t.earlier.frames()
		if len(past) > 0 {
			earlier := make([]uint64, 0, len(past)*maxVisualChanges)
			for _, record := range past {
				earlier = append(earlier, record.changes.frames()...)
			}
			final["earlier"] = earlier
		}
	}
	if t.Depth > 0 {
		memory := make([][2]uint64, 0, len(past))
		for _, item := range past {
			memory = append(memory, [2]uint64{item.id, item.observation.id})
		}
		final["memory"] = memory
		if t.Partition == "history" || t.Partition == "grouped" {
			if ends := journalEnds(past); ends[0] != 0 {
				final["history_ends"] = ends
			}
		}
		if t.Partition == "grouped" && len(past) > 0 {
			final["view_groups"] = observationGroups(past, t.earlier).width
		}
	}
	if !g.truncated {
		p := json.NewDecoder(strings.NewReader(g.body))
		if open, e := p.Token(); e != nil || open != json.Delim('{') {
			return nil, false
		}
		if name, e := p.Token(); e != nil || name != t.Field {
			return nil, false
		}
		var value *string
		if p.Decode(&value) != nil || value == nil || p.More() {
			return nil, false
		}
		if close, e := p.Token(); e != nil || close != json.Delim('}') || p.Decode(new(any)) != io.EOF {
			return nil, false
		}
		final["message"] = *value
		final["finish"] = "eos"
		final["eos"] = true
	}
	payload, err := json.Marshal(final)
	return append(payload, '\n'), err == nil
}
