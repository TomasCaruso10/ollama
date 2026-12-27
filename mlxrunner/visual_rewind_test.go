package mlxrunner

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestVisualRewindEviction(t *testing.T) {
	for _, anchor := range []bool{true, false} {
		for _, limit := range []bool{false, true} {
			var j visualJournal
			var u visualRewind
			for k := uint64(1); k <= 4; k++ {
				turn, c, e := journalExample(t, k)
				turn.Anchor, turn.After = anchor, k-1
				c.Payload, _ = json.Marshal(turn)
				if limit && k == 4 {
					e.Body = json.RawMessage(`{"finish":"length","eos":false}`)
				}
				u.remember(j, c, e)
				j.publish(c, e)
			}
			query, cmd, _ := journalExample(t, 5)
			query.Anchor, query.After = anchor, 3
			if _, ok := j.recall(query, cmd.pinned); ok {
				t.Fatal("unrequested rewind")
			}
			u.cancel(&j, 4)
			u.cancel(&j, 4)
			past, ok := j.recall(query, cmd.pinned)
			if !ok || len(past) != 2 || past[1].id != 3 || u.id != 0 || len(u.prior.rows) != 0 {
				t.Fatal("expected single-level recovery")
			}
			if anchor && past[0].id != 1 || !anchor && past[0].id != 2 {
				t.Fatal("lost predecessor")
			}
			query.After = 4
			if _, ok := j.recall(query, cmd.pinned); ok {
				t.Fatal("revived proposal")
			}
			u.cancel(&j, 3)
			if len(j.rows) != 0 {
				t.Fatal("deeper rollback resurrected input")
			}
		}
	}
}

func TestVisualRewindBoundaries(t *testing.T) {
	for _, test := range []string{"reset", "different scope", "earlier revoked", "different emission", "error", "staged"} {
		t.Run(test, func(t *testing.T) {
			var j visualJournal
			var u visualRewind
			for k := uint64(1); k <= 3; k++ {
				tr, c, ev := journalExample(t, k)
				tr.After = k - 1
				if k == 3 {
					switch test {
					case "reset":
						tr.After = 0
					case "different scope":
						tr.Scope = "another-task"
					case "different emission":
						ev.Frame++
					case "error":
						ev.Event = "error"
					case "staged":
						c.Op = "stage"
					}
				}
				c.Payload, _ = json.Marshal(tr)
				u.remember(j, c, ev)
				j.publish(c, ev)
			}
			if test == "earlier revoked" {
				if u.id != 3 {
					t.Fatal("missing checkpoint")
				}
				u.cancel(&j, 1) // Already evicted from the active window.
			}
			if u.id != 0 {
				t.Fatal("stale checkpoint")
			}
			u.cancel(&j, 3)
			if len(j.rows) != 0 {
				t.Fatal("restored unrelated state")
			}
		})
	}
}

func TestVisualRewindOverWire(t *testing.T) {
	for _, tc := range []struct {
		name        string
		opt, forget bool
		want        uint64
	}{
		{"negotiated", true, false, 1}, {"old client", false, false, 0}, {"cleared", true, true, 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			probe := make(chan uint64, 4)
			srv := httptest.NewServer(visualSession(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				j, _ := r.Context().Value(visualHistoryKey{}).(visualJournal)
				var tip uint64
				if n := len(j.rows); n > 0 {
					tip = j.rows[n-1].id
				}
				probe <- tip
				fmt.Fprintln(w, `{"step":0,"finish":"eos","eos":true,"message":"WAIT"}`)
			})))
			defer srv.Close()
			ctx, cancel := context.WithTimeout(t.Context(), 10*time.Second)
			defer cancel()
			reader, writer := io.Pipe()
			defer writer.Close()
			req, _ := http.NewRequestWithContext(ctx, "POST", srv.URL, reader)
			if tc.opt {
				req.Header.Set("X-Ollama-Visual-Rewind", "1")
			}
			resp, err := srv.Client().Do(req)
			if err != nil {
				t.Fatal(err)
			}
			defer resp.Body.Close()
			if (resp.Header.Get("X-Ollama-Visual-Rewind") == "1") != tc.opt {
				t.Fatal("capability mismatch")
			}
			in, out := json.NewDecoder(resp.Body), json.NewEncoder(writer)
			want := func(op string, id uint64) {
				t.Helper()
				var ev visualUpdate
				if err := in.Decode(&ev); err != nil || ev.Event != op || ev.ID != id {
					t.Fatalf("expected %s/%d got %s/%d: %v", op, id, ev.Event, ev.ID, err)
				}
			}
			round := func(id, after uint64) {
				t.Helper()
				tr, cmd, _ := journalExample(t, id)
				tr.After = after
				cmd.Payload, _ = json.Marshal(tr)
				_, pic, _ := observationData(t, uint8(id)+20)
				if err := out.Encode(visualCommand{Op: "observe", Frame: cmd.Frame, Payload: pic}); err != nil {
					t.Fatal(err)
				}
				want("observed", 0)
				if err := out.Encode(cmd); err != nil {
					t.Fatal(err)
				}
				want("accepted", id)
				want("result", id)
				if got := <-probe; got != after {
					t.Fatalf("history tip %d expected %d", got, after)
				}
			}
			want("ready", 0)
			round(1, 0)
			round(2, 1)
			if tc.forget {
				if err := out.Encode(visualCommand{Op: "forget"}); err != nil {
					t.Fatal(err)
				}
				want("forgotten", 2)
			}
			if err := out.Encode(visualCommand{Op: "cancel", ID: 2}); err != nil {
				t.Fatal(err)
			}
			want("cancel_ack", 2)
			round(3, tc.want)
			if err := out.Encode(visualCommand{Op: "end"}); err != nil {
				t.Fatal(err)
			}
			writer.Close()
			want("bye", 0)
		})
	}
}
