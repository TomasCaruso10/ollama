package mlxrunner

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/ollama/ollama/model/parsers"
)

func (t visualTurn) render(v visualObservation) (CompletionRequest, parsers.Parser, error) {
	in, err := t.input(inklingVisualKind, v)
	if err != nil {
		return CompletionRequest{}, nil, err
	}
	return in.renderInkling()
}

func TestVisualTurnRender(t *testing.T) {
	_, _, raw := observationData(t, 31)
	v := visualObservation{id: 10, jpeg: raw}
	task := visualTurn{Kind: "inkling2", System: "Screen guide", Text: "Descripción [img-0]", Effort: "low", Field: "action", Budget: 512}
	prompt, parser, err := task.render(v)
	if err != nil || parser == nil || len(prompt.Media) != 1 || len(prompt.Media[0].TagOffsets) != 1 || prompt.Options.NumPredict != 512 || !json.Valid(prompt.Format) {
		t.Fatalf("bad rendering: %v", err)
	}
	offset := prompt.Media[0].TagOffsets[0]
	if !strings.HasPrefix(prompt.Prompt[offset:], "[img-0]") || !strings.HasSuffix(prompt.Prompt, task.Text+"<|end_message|>") || !strings.Contains(prompt.Prompt, "Thinking effort level: 0.2") {
		t.Fatal("input text changed")
	}
	for _, mutation := range []func(*visualTurn){
		func(q *visualTurn) { q.Field = "command." },
		func(q *visualTurn) { q.Field = `{"enum":["fixed"]}` },
		func(q *visualTurn) { q.Budget = 513 },
		func(q *visualTurn) { q.Effort = "bad" },
		func(q *visualTurn) { q.Kind = "unknown" },
		func(q *visualTurn) { q.Text = "<|message_model|>" },
	} {
		bad := task
		mutation(&bad)
		if _, _, err := bad.render(v); err == nil {
			t.Fatal("admitted malformed request")
		}
	}
}

func TestVisualTurnRelay(t *testing.T) {
	_, _, raw := observationData(t, 32)
	v := visualObservation{id: 23, jpeg: raw}
	body := []byte(`{"kind":"inkling2","system":"Guide","text":"A screen","field":"action","effort":"low","budget":380}`)
	for _, tc := range []struct {
		output string
		end    int
		finish string
	}{
		{`{"action":"SMUDGE wrong"}`, 0, "eos"},
		{`{"action":"bad handoff"}`, 1, "length"},
		{`{"other":"secret"}`, 0, ""},
		{`{"action":"x","action":"y"}`, 0, ""},
		{`{"action":null}`, 0, ""},
		{`{"action":"z"}`, 2, ""},
		{`{"action":"no close"}`, -1, ""},
	} {
		engine := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/v1/completions" || r.Method != "POST" {
				t.Fatal("unexpected endpoint")
			}
			var generation CompletionRequest
			if json.NewDecoder(r.Body).Decode(&generation) != nil || len(generation.Media) != 1 || !bytes.Equal(raw, generation.Media[0].Data) {
				t.Fatal("missing observation")
			}
			for _, s := range []string{"<|message_model|>", "<|content_thinking|>", "private test marker", "<|end_message|>", "<|message_model|><|content_text|>", tc.output} {
				chunk, _ := json.Marshal(CompletionResponse{Content: s})
				w.Write(chunk[:5])
				w.Write(append(chunk[5:], '\n'))
			}
			if tc.end >= 0 {
				json.NewEncoder(w).Encode(CompletionResponse{Done: true, DoneReason: tc.end, EvalCount: 5})
			}
		})
		out := make(chan visualUpdate, 40)
		ctx := withVisualFrame(t.Context(), v)
		result := runVisualJob(ctx, inklingVisualProvider(engine), visualCommand{ID: 11, Payload: body}, out)
		close(out)
		for step := range out {
			if step.Event != "step" || bytes.Contains(step.Body, []byte("private")) || bytes.Contains(step.Body, []byte("message")) || bytes.Contains(step.Body, []byte("token")) {
				t.Fatal("unexpected token disclosure")
			}
		}
		if tc.finish == "" {
			if result.Event != "error" {
				t.Fatal("invalid completion produced a result")
			}
			continue
		}
		var answer struct{ Finish, Message string }
		if result.Event != "result" || json.Unmarshal(result.Body, &answer) != nil || answer.Finish != tc.finish {
			t.Fatalf("unexpected %d result %q %s", tc.end, result.Event, result.Body)
		}
		if tc.finish == "eos" && answer.Message != "SMUDGE wrong" || tc.finish == "length" && answer.Message != "" {
			t.Fatal("changed completion")
		}
	}
}

func TestVisualTurnScope(t *testing.T) {
	h := inklingVisualProvider(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { t.Fatal("entered scheduler") }))
	for _, body := range []string{"{}", `{"kind":"inkling2","system":"guide","text":"a","field":"event","budget":52,"effort":"low"}`} {
		req := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(body))
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)
		if rec.Code != http.StatusBadRequest {
			t.Fatalf("unpinned acceptance: %d", rec.Code)
		}
	}
}

func TestVisualTurnRevisionsNeverReuseHiddenTokens(t *testing.T) {
	var d visualRevision
	d.begin(visualCommand{providerKind: inklingVisualKind, ID: 1, Frame: 1, Payload: []byte(`{"kind":"inkling2"}`)})
	d.record(visualUpdate{ID: 1, Event: "step", Body: []byte(`{"chunks":1,"step":0,"finish":""}`)})
	cmd := visualCommand{ID: 2, Parent: 1, Frame: 2}
	if !d.inherit(&cmd) || len(cmd.draft) != 0 || string(cmd.Payload) != `{"kind":"inkling2"}` {
		t.Fatal("invalid reissue")
	}
}

func TestVisualTurnNeverForwardsErrors(t *testing.T) {
	_, _, raw := observationData(t, 91)
	body := `{"kind":"inkling2","system":"guide","text":"a","field":"value","budget":32,"effort":"none"}`
	bad := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(400)
		fmt.Fprintln(w, "private input")
	})
	req := httptest.NewRequestWithContext(withVisualFrame(t.Context(), visualObservation{id: 1, jpeg: raw}), http.MethodPost, "/", strings.NewReader(body))
	rec := httptest.NewRecorder()
	inklingVisualProvider(bad).ServeHTTP(rec, req)
	data, err := io.ReadAll(rec.Body)
	if err != nil || bytes.Contains(data, []byte("private")) || rec.Code != 502 {
		t.Fatal("raw failure exposed")
	}
}
