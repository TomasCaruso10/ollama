package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"slices"
	"testing"
	"time"

	"github.com/ollama/ollama/mlx/mlxtest"
)

func TestVisualRevisionInput(t *testing.T) {
	for line, ok := range map[string]bool{
		`{"op":"revise","id":3,"parent":2,"frame":6}`:              true,
		`{"op":"revise","id":2,"parent":2,"frame":6}`:              false,
		`{"op":"revise","id":3,"frame":6}`:                         false,
		`{"op":"revise","id":3,"parent":2}`:                        false,
		`{"op":"revise","id":3,"parent":2,"frame":6,"payload":{}}`: false,
		`{"op":"next","id":4,"parent":3,"payload":{}}`:             false,
		`{"op":"cancel","id":4,"parent":3}`:                        false,
	} {
		if _, got := decodeVisualCommand([]byte(line)); got != ok {
			t.Fatalf("wrong syntax verdict for %s", line)
		}
	}
	var rev visualRevision
	const body = `{"stream_steps":32}`
	rev.begin(visualCommand{ID: 4, Frame: 3, Payload: []byte(body)})
	for i := 0; i < 29; i++ {
		rev.record(visualUpdate{ID: 4, Body: []byte(fmt.Sprintf(`{"token":%d}`, 200+i))})
	}
	if rev.inherit(&visualCommand{Parent: 5, Frame: 9}) || rev.inherit(&visualCommand{Parent: 4, Frame: 3}) {
		t.Fatal("cross-job or older frame")
	}
	cmd := visualCommand{ID: 6, Parent: 4, Frame: 7}
	if !rev.inherit(&cmd) || len(cmd.draft) != visualMaxProvisional || cmd.draft[0] != 200 || cmd.draft[15] != 215 || string(cmd.Payload) != body {
		t.Fatalf("unbounded or corrupted %+v", cmd)
	}
	rev.begin(cmd)
	rev.record(visualUpdate{ID: 6, Body: []byte(`{"agreed":1,"provisional":16,"token":5}`)})
	next := visualCommand{ID: 8, Parent: 6, Frame: 10}
	if !rev.inherit(&next) || !slices.Equal(next.draft, []int32{200, 5}) {
		t.Fatalf("rejected ID reused: %+v", next)
	}
	for _, s := range []string{`"bad"`, `{}`, `{"stream_steps":3,"previous":[5]}`, `{"stream_steps":5,"verify_previous":true}`, `{"stream_steps":0}`} {
		rev.begin(visualCommand{ID: 6, Frame: 1, Payload: []byte(s)})
		if rev.inherit(&next) {
			t.Fatal("invalid parent", s)
		}
	}
}

func TestVisualRevisionOrdered(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
	defer cancel()
	in := make(chan visualCommand, 32)
	out := make(chan visualUpdate, 32)
	done := make(chan struct{})
	const payload = `{"Prompt":"do not replace the goal","stream_steps":12}`
	_, first, _ := observationData(t, 10)
	_, second, _ := observationData(t, 60)
	_, third, _ := observationData(t, 185)
	go func() {
		defer close(done)
		serveVisualSession(ctx, in, func(r visualUpdate) bool { out <- r; return true }, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			view := r.Context().Value(visualFrameKey{}).(visualObservation)
			draft, _ := r.Context().Value(visualDraftKey{}).([]int32)
			var text struct{ Prompt string }
			if json.NewDecoder(r.Body).Decode(&text) != nil || text.Prompt != "do not replace the goal" {
				t.Error("missing initial prompt")
			}
			switch view.id {
			case 1:
				if len(draft) != 0 {
					t.Error("unexpected initial draft")
				}
				fmt.Fprintln(w, `{"token":8,"finish":""}`)
				fmt.Fprintln(w, `{"token":9,"finish":""}`)
			case 2:
				if !slices.Equal(draft, []int32{8, 9}) {
					t.Errorf("first draft %v", draft)
				}
				fmt.Fprintln(w, `{"token":3,"agreed":1,"provisional":2,"finish":""}`)
			case 3:
				if !slices.Equal(draft, []int32{8, 3}) {
					t.Errorf("second draft %v", draft)
				}
				fmt.Fprintln(w, `{"finish":"stop","message":"new"}`)
				return
			default:
				t.Errorf("bad observation %v", view.id)
			}
			<-r.Context().Done()
			fmt.Fprintln(w, `{"finish":"stop","message":"obsolete"}`)
		}))
	}()
	want := func(event string, id, frame uint64) {
		t.Helper()
		select {
		case r := <-out:
			if r.Event != event || r.ID != id || r.Frame != frame || bytes.Contains(r.Body, []byte("obsolete")) {
				t.Fatalf("unexpected event: %+v, want %s %d %d", r, event, id, frame)
			}
		case <-ctx.Done():
			t.Fatal("timed out")
		}
	}
	in <- visualCommand{Op: "observe", Frame: 1, Payload: first}
	want("observed", 0, 1)
	in <- visualCommand{Op: "next", Frame: 1, ID: 1, Payload: []byte(payload)}
	want("accepted", 1, 1)
	want("step", 1, 1)
	want("step", 1, 1)
	in <- visualCommand{Op: "revise", ID: 2, Parent: 1, Frame: 1}
	want("conflict", 2, 1)
	in <- visualCommand{Op: "observe", Frame: 2, Payload: second}
	want("observed", 0, 2)
	in <- visualCommand{Op: "revise", ID: 3, Parent: 1, Frame: 2}
	want("discard", 1, 1)
	want("accepted", 3, 2)
	want("step", 3, 2)
	in <- visualCommand{Op: "observe", Frame: 3, Payload: third}
	want("observed", 0, 3)
	in <- visualCommand{Op: "revise", ID: 4, Parent: 3, Frame: 3}
	want("discard", 3, 2)
	want("accepted", 4, 3)
	want("result", 4, 3)
	in <- visualCommand{Op: "revise", ID: 5, Parent: 4, Frame: 3}
	want("conflict", 5, 3)
	in <- visualCommand{Op: "end"}
	want("bye", 0, 0)
	<-done
}

func TestVisualRevisionLimit(t *testing.T) {
	_, _, data := observationData(t, 32)
	outer := t.Context()
	mlxtest.Run(t, func(t *mlxtest.T) {
		n := 0
		m := &rebaseModel{}
		m.calls = &n
		r := &Runner{Model: m, Tokenizer: newTestTokenizer(t, []int32{7}), contextLength: 64, parallel: 1, visual: newVisualCache(4096), Requests: make(chan queuedRequest, 1)}
		defer r.visual.close()
		scheduler := &batchScheduler{r: r, slots: make([]*batchSlot, 1)}
		for _, tc := range []struct {
			draft           []int32
			steps, expected int
			verdict         string
		}{
			{[]int32{2}, 2, 1, "length"},
			{[]int32{3}, 2, 2, "length"},
			{[]int32{2, 3}, 3, 1, "eos"},
			{[]int32{2, 4}, 3, 2, "eos"},
			{[]int32{2, 3}, 2, 0, ""},
		} {
			body := fmt.Sprintf(`{"Prompt":"[img-0]","Media":[{"id":0,"Kind":"image","tag_offsets":[0]}],"stream_steps":%d}`, tc.steps)
			w := httptest.NewRecorder()
			ctx := withVisualDraft(withVisualFrame(outer, visualObservation{id: 5, jpeg: data}), tc.draft)
			req := httptest.NewRequestWithContext(ctx, http.MethodPost, "/", bytes.NewBufferString(body))
			done := make(chan struct{})
			go func() { defer close(done); r.visualNext()(w, req) }()
			count := 0
		loop:
			for {
				select {
				case job := <-r.Requests:
					count++
					scheduler.admit(job)
					scheduler.step()
				case <-done:
					break loop
				case <-time.After(4 * time.Second):
					t.Fatal("evaluation stuck")
				}
			}
			if count != tc.expected {
				t.Fatalf("budget for %+v: %d %s", tc, count, w.Body.String())
			}
			if tc.expected == 0 {
				if w.Code != 400 {
					t.Fatal("accepted overlong prefix")
				}
				continue
			}
			dec := json.NewDecoder(w.Body)
			var s struct{ Finish, Message string }
			for range count {
				if err := dec.Decode(&s); err != nil {
					t.Fatal(err)
				}
			}
			if s.Finish != tc.verdict || s.Message != "23" || dec.More() {
				t.Fatalf("terminal step %+v", s)
			}
		}
	})
}
