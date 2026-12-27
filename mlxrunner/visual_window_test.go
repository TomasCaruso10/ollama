package mlxrunner

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestVisualWindowNegotiation(t *testing.T) {
	for _, c := range []struct {
		endpoint, flag, rewind string
		ok                     bool
	}{
		{"converse", "1", "", true}, {"session", "1", "", false}, {"converse", "1", "1", false}, {"converse", "", "", false}, {"converse", "2", "", false},
	} {
		r := httptest.NewRequest(http.MethodPost, "/v1/vision/"+c.endpoint, nil)
		w := httptest.NewRecorder()
		r.Header.Set(visualWindowHeader, c.flag)
		r.Header.Set("X-Ollama-Visual-Rewind", c.rewind)
		ctx := visualWindowContext(w, r, r.Context())
		if (ctx.Value(visualWindowKey{}) == true) != c.ok || (w.Header().Get(visualWindowHeader) == "1") != c.ok {
			t.Fatal("negotiation", c)
		}
	}
}

func windowRequest(t *testing.T, id uint64, frame uint64, n uint8) visualCommand {
	t.Helper()
	payload, err := json.Marshal(visualTurn{Kind: "inkling2", System: "A", Text: "B", Field: "action", Changes: n, Effort: "minimal", Budget: 512})
	if err != nil {
		t.Fatal(err)
	}
	return visualCommand{providerKind: inklingVisualKind, Op: "next", ID: id, Frame: frame, Payload: payload}
}

func TestVisualWindowTransaction(t *testing.T) {
	var views visualFrames
	var b visualWindow
	for i := 1; i <= 3; i++ {
		_, p, _ := observationData(t, uint8(i))
		if _, ok := views.observe(uint64(i), p); !ok {
			t.Fatal("image")
		}
	}
	bad := windowRequest(t, 1, 3, 2)
	bad.Payload = []byte(`{"kind":"inkling2","changes":2,"depth":1,"scope":"other"}`)
	for _, cmd := range []visualCommand{bad, windowRequest(t, 1, 2, 1), windowRequest(t, 1, 3, 1), windowRequest(t, 1, 3, 3)} {
		if b.bind(&cmd, &views) || b.floor != 0 || cmd.changes.n != 0 {
			t.Fatal("unexpected approval")
		}
	}
	cmd := windowRequest(t, 1, 3, 2)
	if !b.bind(&cmd, &views) || b.floor != 3 || fmt.Sprint(cmd.changes.frames()) != "[1 2]" {
		t.Fatal("wrong order")
	}
	if replay := windowRequest(t, 2, 3, 0); b.bind(&replay, &views) {
		t.Fatal("replay")
	}
	_, p, _ := observationData(t, 4)
	views.observe(5, p)
	miss := windowRequest(t, 2, 5, 1)
	if b.bind(&miss, &views) || b.floor != 3 {
		t.Fatal("skipped frame")
	}
	b.floor = 5
	views.observe(6, p)
	one := windowRequest(t, 3, 6, 0)
	if !b.bind(&one, &views) || one.changes.n != 0 {
		t.Fatal("independent transaction")
	}
}

func TestVisualWindowBarrier(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.WithValue(t.Context(), visualWindowKey{}, true), 6*time.Second)
	defer cancel()
	in := make(chan visualCommand, 16)
	out := make(chan visualUpdate, 32)
	end := make(chan struct{})
	defer func() { cancel(); <-end }()
	go func() {
		defer close(end)
		serveVisualSession(ctx, in, func(ev visualUpdate) bool { out <- ev; return true }, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			v := r.Context().Value(visualFrameKey{}).(visualObservation)
			earlier, _ := r.Context().Value(visualChangesKey{}).(visualChanges)
			fmt.Fprintf(w, "{\"finish\":\"stop\",\"message\":\"%v/%d\"}\n", earlier.frames(), v.id)
		}))
	}()
	receive := func(event string) visualUpdate {
		t.Helper()
		select {
		case v := <-out:
			if v.Event != event {
				t.Fatalf("got %+v want %s", v, event)
			}
			return v
		case <-ctx.Done():
			t.Fatal("timeout")
		}
		return visualUpdate{}
	}
	observe := func(i uint64) {
		_, body, _ := observationData(t, uint8(i))
		in <- visualCommand{Op: "observe", Frame: i, Payload: body}
		if receive("observed").Frame != i {
			t.Fatal("wrong frame")
		}
	}
	observe(1)
	observe(2)
	in <- windowRequest(t, 1, 2, 1)
	receive("accepted")
	if ev := receive("result"); string(ev.Body) != `{"finish":"stop","message":"[1]/2"}` {
		t.Fatal(string(ev.Body))
	}
	observe(3)
	in <- visualCommand{Op: "forget"}
	receive("forgotten")
	observe(4)
	in <- windowRequest(t, 2, 4, 0)
	receive("accepted")
	if ev := receive("result"); string(ev.Body) != `{"finish":"stop","message":"[]/4"}` {
		t.Fatal(string(ev.Body))
	}
	observe(5)
	in <- windowRequest(t, 3, 5, 1)
	receive("invalid")
}
