package mlxrunner

import (
	"bytes"
	"encoding/json"
	"net/http"
	"testing"
)

func TestVisualHeadroomBudget(t *testing.T) {
	_, _, raw := observationData(t, 31)
	v := visualObservation{id: 9, jpeg: raw}
	task := visualTurn{Kind: "inkling2", System: "Inspect", Text: "Read", Field: "action", Effort: "minimal", Budget: 512}
	base, _, err := task.render(v)
	if err != nil || base.Options.NumPredict != 512 {
		t.Fatal("baseline")
	}
	for _, extra := range []int{1, 96, 384} {
		task.Headroom = extra
		next, _, err := task.render(v)
		if err != nil || next.Options.NumPredict != 512+extra || next.Prompt != base.Prompt || !bytes.Equal(next.Format, base.Format) {
			t.Fatal("unexpected changes to generation")
		}
	}
	for _, mutate := range []func(*visualTurn){
		func(q *visualTurn) { q.Headroom = -1 },
		func(q *visualTurn) { q.Headroom = 385 },
		func(q *visualTurn) { q.Budget = 513 },
		func(q *visualTurn) { q.Budget = 1 },
		func(q *visualTurn) { q.Measure = true },
		func(q *visualTurn) { q.Allowance = 128 },
		func(q *visualTurn) { q.Effort = "none" },
	} {
		q := task
		mutate(&q)
		if _, _, err := q.render(v); err == nil {
			t.Fatal("invalid generation budget accepted")
		}
	}
}

func TestVisualHeadroomRelay(t *testing.T) {
	_, _, raw := observationData(t, 32)
	v := visualObservation{id: 2, jpeg: raw}
	body := []byte(`{"kind":"inkling2","system":"Guide","text":"A screen","field":"action","effort":"minimal","budget":512,"headroom":384}`)
	for _, reason := range []int{0, 1} {
		requests := 0
		engine := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			requests++
			var generation CompletionRequest
			if json.NewDecoder(r.Body).Decode(&generation) != nil || generation.Options.NumPredict != 896 {
				t.Fatal("wrong cap")
			}
			enc := json.NewEncoder(w)
			for _, marker := range []string{"<|message_model|>", "<|content_thinking|>"} {
				enc.Encode(CompletionResponse{Content: marker})
			}
			for range 891 {
				enc.Encode(CompletionResponse{Content: "hidden"})
			}
			for _, marker := range []string{"<|end_message|>", "<|message_model|><|content_text|>", `{"action":"unmodified!"}`} {
				enc.Encode(CompletionResponse{Content: marker})
			}
			enc.Encode(CompletionResponse{Done: true, DoneReason: reason, EvalCount: 896})
		})
		out := make(chan visualUpdate, 70)
		result := runVisualJob(withVisualFrame(t.Context(), v), inklingVisualProvider(engine), visualCommand{ID: 11, Payload: body}, out)
		close(out)
		if len(out) != 39 || requests != 1 {
			t.Fatalf("requests %d, progress %d", requests, len(out))
		}
		for event := range out {
			if event.Event != "step" || bytes.Contains(event.Body, []byte("hidden")) || bytes.Contains(event.Body, []byte("message")) {
				t.Fatal("unexpected step")
			}
		}
		var answer struct {
			Headroom, Step  int
			Finish, Message string
		}
		if result.Event != "result" || json.Unmarshal(result.Body, &answer) != nil || answer.Headroom != 384 || answer.Step != 39 {
			t.Fatalf("missing receipt %s", result.Event)
		}
		if (reason == 0 && (answer.Finish != "eos" || answer.Message != "unmodified!")) || (reason == 1 && (answer.Finish != "length" || answer.Message != "")) {
			t.Fatal("edited or exposed truncated action")
		}
	}
}
