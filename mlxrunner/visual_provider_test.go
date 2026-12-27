package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"
	"time"
)

// No model, sampler or desktop. Exercise the real duplex endpoint with a
// different provider, including a backend that returns success after cancel.
func TestVisualProviderContinuousSession(t *testing.T) {
	const kind = "alternate"
	calls := make(chan visualInput, 10)
	p := visualProvider{kind: kind, generate: func(ctx context.Context, in visualInput, progress func(int) error) (visualGeneration, error) {
		calls <- in
		switch in.observations[len(in.observations)-1].id {
		case 2, 4:
			if err := progress(1); err != nil {
				return visualGeneration{}, err
			}
			<-ctx.Done()
			return visualGeneration{body: `{"action":"STALE"}`}, nil
		default:
			return visualGeneration{body: `{"action":"DONE"}`}, nil
		}
	}}
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/vision/converse", p.session())
	srv := httptest.NewServer(mux)
	defer srv.Close()
	ctx, cancel := context.WithTimeout(t.Context(), 8*time.Second)
	defer cancel()
	r, w := io.Pipe()
	defer w.Close()
	req, err := http.NewRequestWithContext(ctx, "POST", srv.URL+"/v1/vision/converse", r)
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("X-Ollama-Visual-Rewind", "1")
	resp, err := srv.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	in, out := json.NewDecoder(resp.Body), json.NewEncoder(w)
	send := func(c visualCommand) {
		t.Helper()
		if err := out.Encode(c); err != nil {
			t.Fatal(err)
		}
	}
	want := func(event string, id uint64) visualUpdate {
		t.Helper()
		var ev visualUpdate
		if err := in.Decode(&ev); err != nil || ev.Event != event || ev.ID != id || bytes.Contains(ev.Body, []byte("STALE")) {
			t.Fatalf("want %s/%d, got %+v: %v", event, id, ev, err)
		}
		return ev
	}
	observe := func(id uint64) {
		t.Helper()
		_, pic, _ := observationData(t, uint8(id))
		send(visualCommand{Op: "observe", Frame: id, Payload: pic})
		if want("observed", 0).Frame != id {
			t.Fatal("wrong observation")
		}
	}
	next := func(id, after uint64, text string) {
		t.Helper()
		turn := visualTurn{Kind: kind, Text: text, System: "guide", Budget: 64, Scope: "desk", Field: "action", Depth: 1, After: after, Changes: 1}
		payload, err := json.Marshal(turn)
		if err != nil {
			t.Fatal(err)
		}
		send(visualCommand{Op: "next", ID: id, Frame: id, Payload: payload})
		want("accepted", id)
	}
	check := func(text string, ids ...uint64) {
		t.Helper()
		select {
		case got := <-calls:
			var frames []uint64
			for _, v := range got.observations {
				frames = append(frames, v.id)
			}
			if !slices.Equal(frames, ids) || got.messages[len(got.messages)-1].Content != text {
				t.Fatalf("unexpected turn %q, frames %v", got.turn.Text, frames)
			}
			var history []string
			for _, m := range got.messages {
				if m.Role == "assistant" {
					history = append(history, m.Content)
				}
			}
			if len(ids) == 1 && len(history) != 0 || len(ids) > 1 && !slices.Equal(history, []string{`{"action":"DONE"}`}) {
				t.Fatalf("history: %v", history)
			}
		case <-ctx.Done():
			t.Fatal("missing inference")
		}
	}
	want("ready", 0)
	observe(1)
	next(1, 0, "first")
	if !bytes.Contains(want("result", 1).Body, []byte(`"message":"DONE"`)) {
		t.Fatal("missing first answer")
	}
	check("first", 1)
	observe(2)
	next(2, 1, "continue")
	want("step", 2)
	check("continue", 1, 2)
	observe(3)
	send(visualCommand{Op: "revise", ID: 3, Parent: 2, Frame: 3})
	want("discard", 2)
	want("accepted", 3)
	ev := want("result", 3)
	if !bytes.Contains(ev.Body, []byte(`"changes":[2]`)) || !bytes.Contains(ev.Body, []byte(`"memory":[[1,1]]`)) {
		t.Fatalf("wrong receipts %s", ev.Body)
	}
	check("continue", 1, 2, 3)
	// Revoke the published result and restore the last confirmed snapshot.
	send(visualCommand{Op: "cancel", ID: 3})
	want("cancel_ack", 3)
	observe(4)
	next(4, 1, "obsolete")
	want("step", 4)
	check("obsolete", 1, 4)
	send(visualCommand{Op: "cancel", ID: 4})
	want("discard", 4)
	want("cancel_ack", 4)
	observe(5)
	next(5, 0, "new goal")
	want("result", 5)
	check("new goal", 5)
	send(visualCommand{Op: "forget"})
	want("forgotten", 5)
	observe(6)
	next(6, 5, "no replay")
	if want("error", 6).Status != http.StatusConflict {
		t.Fatal("history survived forget")
	}
	observe(7)
	next(7, 0, "fresh")
	want("result", 7)
	check("fresh", 7)
	send(visualCommand{Op: "end"})
	want("bye", 0)
}

func TestVisualProviderBoundary(t *testing.T) {
	turn, cmd, _ := journalExample(t, 1)
	turn.Kind = "alternate"
	for _, tc := range []struct {
		name, kind, body string
		failure          error
		status           int
	}{
		{"foreign", "inkling2", "", nil, 400},
		{"empty", "alternate", "", nil, 502},
		{"error", "alternate", `{"action":"ignored"}`, errors.New("private failure"), 502},
		{"extra", "alternate", `{"action":"ignored","other":1}`, nil, 502},
		{"duplicate", "alternate", `{"action":"ignored","action":"duplicate"}`, nil, 502},
		{"trailing", "alternate", `{"action":"ignored"}{}`, nil, 502},
		{"oversize", "alternate", strings.Repeat("a", 65537), nil, 502},
	} {
		t.Run(tc.name, func(t *testing.T) {
			called := false
			p := visualProvider{kind: tc.kind, generate: func(context.Context, visualInput, func(int) error) (visualGeneration, error) {
				called = true
				return visualGeneration{body: tc.body}, tc.failure
			}}
			body, _ := json.Marshal(turn)
			ctx := (visualJournal{}).with(withVisualFrame(t.Context(), cmd.pinned))
			w := httptest.NewRecorder()
			p.ServeHTTP(w, httptest.NewRequestWithContext(ctx, "POST", "/", bytes.NewReader(body)))
			if called != (turn.Kind == tc.kind) || w.Code != tc.status || strings.Contains(w.Body.String(), "private") || strings.Contains(w.Body.String(), "ignored") {
				t.Fatalf("called=%t response=%d %q", called, w.Code, w.Body.String())
			}
		})
	}
}

func TestVisualProviderWindowBinding(t *testing.T) {
	var views visualFrames
	for id := uint64(1); id <= 2; id++ {
		_, pic, _ := observationData(t, uint8(id))
		if _, ok := views.observe(id, pic); !ok {
			t.Fatal("frame")
		}
	}
	var window visualWindow
	cmd := windowRequest(t, 1, 2, 1)
	cmd.providerKind = "alternate"
	if window.bind(&cmd, &views) || window.floor != 0 {
		t.Fatal("foreign transaction")
	}
	cmd.Payload = bytes.Replace(cmd.Payload, []byte("inkling2"), []byte("alternate"), 1)
	if !window.bind(&cmd, &views) || !slices.Equal(cmd.changes.frames(), []uint64{1}) {
		t.Fatal("missing frame")
	}
}
