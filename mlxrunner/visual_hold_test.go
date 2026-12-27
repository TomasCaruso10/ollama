package mlxrunner

import (
	"context"
	"fmt"
	"net/http"
	"testing"
	"time"
)

func TestVisualHeldSyntax(t *testing.T) {
	for raw, ok := range map[string]bool{
		`{"op":"stage","id":1,"frame":2,"payload":{}}`:            true,
		`{"op":"commit","id":1,"frame":3,"payload":{}}`:           true,
		`{"op":"stage","id":1,"frame":2,"payload":null}`:          false,
		`{"op":"stage","frame":2,"payload":{}}`:                   false,
		`{"op":"stage","id":1,"frame":2,"parent":1,"payload":{}}`: false,
		`{"op":"commit","id":1,"payload":{}}`:                     false,
		`{"op":"commit","id":1,"frame":3,"payload":[]}`:           false,
	} {
		if _, got := decodeVisualCommand([]byte(raw)); ok != got {
			t.Errorf("syntax of %s", raw)
		}
	}
	noWrite := func(ev visualUpdate) bool { t.Errorf("unexpected event %s", ev.Event); return true }
	h := &visualHold{id: 2, frame: 3}
	if h.collect(visualUpdate{Event: "result", ID: 2, Frame: 3, Body: make([]byte, (1<<20)+1)}, noWrite) ||
		h.collect(visualUpdate{Event: "result", ID: 1, Frame: 3}, noWrite) {
		t.Fatal("released oversized or unrelated update")
	}
}

func TestVisualCommitBarrier(t *testing.T) {
	for _, phase := range []string{"running", "ready"} {
		for _, mode := range []string{"release", "cancel", "text", "revert", "replay", "replace", "stop", "disconnect", "missing", "stale"} {
			t.Run(phase+"/"+mode, func(t *testing.T) {
				input := make(chan visualCommand, 50)
				output := make(chan visualUpdate, 60)
				worker := make(chan struct{})
				ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
				defer cancel()
				go func() {
					defer close(output)
					serveVisualSession(ctx, input, func(ev visualUpdate) bool { output <- ev; return true }, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
						fmt.Fprintln(w, `{"step":0,"finish":"","token":1}`)
						if phase == "running" {
							select {
							case <-worker:
							case <-r.Context().Done():
							}
						}
						fmt.Fprintln(w, `{"step":1,"finish":"stop","token":2}`)
					}))
				}()
				want := func(name string, id uint64) {
					t.Helper()
					select {
					case v, ok := <-output:
						if !ok || v.Event != name || v.ID != id {
							t.Fatalf("got %+v want %s/%d", v, name, id)
						}
						if (name == "step" || name == "result") != (len(v.Body) > 0) {
							t.Fatal("wrong body visibility", name)
						}
					case <-ctx.Done():
						t.Fatal(name, ctx.Err())
					}
				}
				_, a, _ := observationData(t, 40)
				_, b, _ := observationData(t, 180)
				payload := []byte(`{"stream_steps":2,"Prompt":"document"}`)
				observe := func(id uint64, p []byte) {
					input <- visualCommand{Op: "observe", Frame: id, Payload: p}
					want("observed", 0)
				}
				observe(1, a)
				input <- visualCommand{Op: "stage", ID: 1, Frame: 1, Payload: payload}
				want("accepted", 1)
				want("working", 1)
				if phase == "ready" {
					want("staged", 1)
				}
				cmd := visualCommand{Op: "commit", ID: 1, Frame: 12, Payload: payload}
				if mode != "missing" {
					for f := uint64(2); f <= 12; f++ {
						observe(f, a)
					}
				}
				switch mode {
				case "release", "replay":
					input <- cmd
					want("committed", 1)
					close(worker)
					want("step", 1)
					want("result", 1)
					if mode == "replay" {
						input <- cmd
						want("conflict", 1)
					}
				case "text", "missing", "stale":
					if mode == "text" {
						cmd.Payload = []byte(`{"stream_steps":2,"Prompt":"documents"}`)
					}
					if mode == "missing" {
						cmd.Frame = 1
					}
					if mode == "stale" {
						cmd.Frame = 11
					}
					input <- cmd
					want("discard", 1)
					want("conflict", 1)
				case "revert":
					input <- visualCommand{Op: "observe", Frame: 13, Payload: b}
					want("discard", 1)
					want("observed", 0)
					observe(14, a)
					cmd.Frame = 14
					input <- cmd
					want("conflict", 1)
				case "cancel":
					input <- visualCommand{Op: "cancel", ID: 1}
					want("discard", 1)
					want("cancel_ack", 1)
				case "replace":
					input <- visualCommand{Op: "next", ID: 2, Frame: 12, Payload: payload}
					want("discard", 1)
					want("accepted", 2)
					close(worker)
					want("step", 2)
					want("result", 2)
				}
				if mode == "disconnect" {
					close(input)
				} else {
					input <- visualCommand{Op: "end"}
					if mode == "stop" {
						want("discard", 1)
					}
					want("bye", 0)
				}
				select {
				case ev, ok := <-output:
					if ok {
						t.Fatalf("unexpected output %+v", ev)
					}
				case <-ctx.Done():
					t.Fatal("session leaked")
				}
			})
		}
	}
}
