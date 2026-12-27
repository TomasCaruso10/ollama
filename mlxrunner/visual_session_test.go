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

func TestVisualSessionDecode(t *testing.T) {
	for line, want := range map[string]bool{
		`{"op":"next","id":1,"payload":{"Prompt":"hello"}}`: true,
		`{"op":"cancel","id":1}`:                            true,
		`{"op":"end"}`:                                      true,
		`{"op":"next","id":0,"payload":{}}`:                 false,
		`{"op":"cancel","id":2,"payload":{}}`:               false,
		`{"op":"next","id":3,"payload":null}`:               false,
		`{"op":"end","unexpected":true}`:                    false,
		`{"op":"end"}{}`:                                    false,
	} {
		if _, ok := decodeVisualCommand([]byte(line)); ok != want {
			t.Errorf("parse %s: %v", line, ok)
		}
	}
}

func TestVisualSessionReplacementFence(t *testing.T) {
	cmds := make(chan visualCommand)
	out := make(chan visualUpdate, 32)
	release := make(chan struct{})
	abort := make(chan struct{})
	ctx, stop := context.WithTimeout(context.Background(), 5*time.Second)
	defer stop()
	mock := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		p, _ := io.ReadAll(r.Body)
		if string(p) == "old" {
			fmt.Fprintln(w, `{"step":0,"finish":"","message":"KEY"}`)
			<-r.Context().Done()
			close(abort)
			select {
			case <-release:
			case <-ctx.Done():
			}
			fmt.Fprintln(w, `{"step":1,"finish":"stop","message":"KEY BackSpace"}`)
			return
		}
		fmt.Fprintf(w, "{\"finish\":\"stop\",\"message\":%q}\n", p)
	})
	done := make(chan struct{})
	go func() {
		defer close(done)
		serveVisualSession(ctx, cmds, func(u visualUpdate) bool { out <- u; return true }, mock)
	}()
	input := func(op string, id uint64, body string) {
		t.Helper()
		select {
		case cmds <- visualCommand{Op: op, ID: id, Payload: []byte(body)}:
		case <-ctx.Done():
			t.Fatal("no command reader")
		}
	}
	want := func(event string, id uint64) visualUpdate {
		t.Helper()
		select {
		case ev := <-out:
			if ev.Event != event || ev.ID != id {
				t.Fatalf("got %v, want %s %d", ev, event, id)
			}
			return ev
		case <-ctx.Done():
			t.Fatal("no result")
		}
		return visualUpdate{}
	}
	input("next", 1, "old")
	want("accepted", 1)
	want("step", 1)
	input("next", 2, "will never run")
	want("discard", 1)
	want("accepted", 2)
	select {
	case <-abort:
	case <-ctx.Done():
		t.Fatal("no context cancellation")
	}
	input("next", 3, "current")
	want("discard", 2)
	want("accepted", 3)
	input("cancel", 1, "")
	want("cancel_ack", 1)
	close(release)
	res := want("result", 3)
	if string(res.Body) != `{"finish":"stop","message":"current"}` {
		t.Fatalf("changed reply: %s", res.Body)
	}
	input("next", 3, "duplicate")
	want("invalid", 3)
	<-done
}

func TestVisualSessionBrokenReplies(t *testing.T) {
	for _, line := range []string{"", "not json\n", "{\n", "{\"step\":0,\"finish\":\"\"}\n", "{}\n{}\n", "{}"} {
		out := make(chan visualUpdate, 2)
		response := runVisualJob(t.Context(), http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			io.WriteString(w, line)
		}), visualCommand{ID: 3}, out)
		if response.Event != "error" {
			t.Errorf("accepted %q: %v", line, response)
		}
	}
}

func TestVisualSessionWire(t *testing.T) {
	srv := httptest.NewServer(visualSession(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		p, _ := io.ReadAll(r.Body)
		if string(p) == `{"prepare_only":true}` {
			fmt.Fprintln(w, `{"tokens":55}`)
			return
		}
		fmt.Fprintln(w, `{"step":0,"finish":"","message":"TYPE"}`)
		if string(p) == `{"wait":true}` {
			<-r.Context().Done()
			return
		}
		fmt.Fprintln(w, `{"step":1,"finish":"stop","message":"TYPE yes"}`)
	})))
	defer srv.Close()
	ctx, cancel := context.WithTimeout(t.Context(), 8*time.Second)
	defer cancel()
	read, write := io.Pipe()
	defer write.Close()
	req, _ := http.NewRequestWithContext(ctx, "POST", srv.URL, read)
	resp, err := srv.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	decoder := json.NewDecoder(resp.Body)
	want := func(event string, id uint64) {
		t.Helper()
		var got visualUpdate
		if err := decoder.Decode(&got); err != nil {
			t.Fatalf("%s: %v", event, err)
		}
		if got.Event != event || got.ID != id {
			t.Fatalf("got %v, want %s %d", got, event, id)
		}
	}
	want("ready", 0)
	fmt.Fprintln(write, `{"op":"next","id":2,"payload":{"wait":true}}`)
	want("accepted", 2)
	want("step", 2)
	fmt.Fprintln(write, `{"op":"cancel","id":2}`)
	want("discard", 2)
	want("cancel_ack", 2)
	fmt.Fprintln(write, `{"op":"next","id":3,"payload":{"prepare_only":true}}`)
	want("accepted", 3)
	want("result", 3)
	fmt.Fprintln(write, `{"op":"next","id":4,"payload":{}}`)
	want("accepted", 4)
	want("step", 4)
	want("result", 4)
	fmt.Fprintln(write, `{"op":"end"}`)
	write.Close()
	want("bye", 0)
}

func TestVisualSessionDisconnect(t *testing.T) {
	ctx, stop := context.WithTimeout(t.Context(), 4*time.Second)
	defer stop()
	commands := make(chan visualCommand, 1)
	commands <- visualCommand{Op: "next", ID: 1, Payload: []byte("{}")}
	started, ended := make(chan struct{}), make(chan struct{})
	done := make(chan struct{})
	go func() {
		defer close(done)
		serveVisualSession(ctx, commands, func(u visualUpdate) bool { return true }, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			close(started)
			<-r.Context().Done()
			close(ended)
		}))
	}()
	select {
	case <-started:
	case <-ctx.Done():
		t.Fatal("no worker")
	}
	close(commands)
	select {
	case <-done:
	case <-ctx.Done():
		t.Fatal("worker not joined")
	}
	select {
	case <-ended:
	default:
		t.Fatal("worker still running")
	}
}

func TestVisualSessionPublicationFailure(t *testing.T) {
	for _, cut := range []string{"step", "result"} {
		t.Run(cut, func(t *testing.T) {
			ctx, stop := context.WithTimeout(t.Context(), 4*time.Second)
			defer stop()
			commands := make(chan visualCommand, 1)
			commands <- visualCommand{Op: "next", ID: 1, Payload: []byte("{}")}
			started := make(chan context.Context, 1)
			ended := make(chan struct{})
			serve := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				defer close(ended)
				started <- r.Context()
				if cut == "step" {
					fmt.Fprintln(w, `{"step":0,"finish":"","message":"KEY"}`)
					<-r.Context().Done()
					return
				}
				fmt.Fprintln(w, `{"step":0,"finish":"stop","message":"WAIT"}`)
			})
			failed := false
			serveVisualSession(ctx, commands, func(u visualUpdate) bool {
				if failed {
					t.Fatalf("published %q after losing client", u.Event)
				}
				failed = u.Event == cut
				return !failed
			}, serve)
			if !failed || ctx.Err() != nil {
				t.Fatal("session did not close on publication failure")
			}
			select {
			case <-ended:
			default:
				t.Fatal("returned before worker stopped")
			}
			select {
			case job := <-started:
				if job.Err() != context.Canceled {
					t.Fatalf("job still active or expired instead of cancelled: %v", job.Err())
				}
			default:
				t.Fatal("worker did not start")
			}
		})
	}
}

// Raw decision mocks in the original suite speak the local protocol.
func serveVisualSession(parent context.Context, commands <-chan visualCommand, send func(visualUpdate) bool, decision http.Handler) {
	serveVisualSessionFor(inklingVisualKind, parent, commands, send, decision)
}
