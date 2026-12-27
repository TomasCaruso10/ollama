package mlxrunner

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"testing"
	"time"
)

func TestVisualForgetDecode(t *testing.T) {
	for line, want := range map[string]bool{
		`{"op":"forget"}`:              true,
		`{"op":"forget","parent":2}`:   false,
		`{"op":"forget","payload":{}}`: false,
		`{"op":"forget","id":2}`:       false,
		`{"op":"forget","frame":1}`:    false,
	} {
		if _, ok := decodeVisualCommand([]byte(line)); ok != want {
			t.Errorf("decode %q: %t", line, ok)
		}
	}
}

type epochTest struct {
	t   *testing.T
	in  chan visualCommand
	out chan visualUpdate
	end chan struct{}
}

func startEpoch(t *testing.T, fn http.HandlerFunc) *epochTest {
	t.Helper()
	e := &epochTest{t, make(chan visualCommand, 16), make(chan visualUpdate, 24), make(chan struct{})}
	ctx, cancel := context.WithTimeout(t.Context(), 7*time.Second)
	go func() {
		defer close(e.end)
		serveVisualSession(ctx, e.in, func(v visualUpdate) bool {
			select {
			case e.out <- v:
				return true
			case <-ctx.Done():
				return false
			}
		}, fn)
	}()
	t.Cleanup(func() {
		cancel()
		select {
		case <-e.end:
		case <-time.After(2 * time.Second):
			t.Error("session did not shut down")
		}
	})
	return e
}

func (e *epochTest) want(event string, id, frame uint64) {
	e.t.Helper()
	select {
	case msg := <-e.out:
		if msg.Event != event || msg.ID != id || msg.Frame != frame {
			e.t.Fatalf("wanted %s %d/%d, got %s %d/%d", event, id, frame, msg.Event, msg.ID, msg.Frame)
		}
	case <-time.After(3 * time.Second):
		e.t.Fatalf("no %s", event)
	}
}

func TestVisualForgetNoReplay(t *testing.T) {
	sha, data, _ := observationData(t, 55)
	for _, tc := range []struct {
		name      string
		command   visualCommand
		event     string
		id, frame uint64
	}{
		{"same-frame", visualCommand{Op: "observe", Frame: 7, Payload: data}, "invalid", 0, 7},
		{"old-pixel-alias", visualCommand{Op: "observe", Frame: 8, Payload: json.RawMessage(fmt.Sprintf(`{"sha256":%q}`, sha))}, "invalid", 0, 8},
		{"old-pixel-reference", visualCommand{Op: "next", ID: 10, Frame: 7, Payload: json.RawMessage("{}")}, "invalid", 10, 7},
		{"ticket-reuse", visualCommand{Op: "next", ID: 9, Payload: json.RawMessage("{}")}, "invalid", 9, 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			e := startEpoch(t, func(w http.ResponseWriter, r *http.Request) {
				fmt.Fprintln(w, `{"step":0,"finish":"stop","message":"hello"}`)
			})
			e.in <- visualCommand{Op: "observe", Frame: 7, Payload: data}
			e.want("observed", 0, 7)
			e.in <- visualCommand{Op: "next", ID: 9, Frame: 7, Payload: json.RawMessage("{}")}
			e.want("accepted", 9, 7)
			e.want("result", 9, 7)
			e.in <- visualCommand{Op: "forget"}
			e.want("forgotten", 9, 7)
			e.in <- tc.command
			e.want(tc.event, tc.id, tc.frame)
		})
	}
}

func TestVisualForgetRetired(t *testing.T) {
	_, data, _ := observationData(t, 211)
	release := make(chan struct{})
	ctx := t.Context()
	exited := make(chan struct{})
	retire := make(chan struct{})
	e := startEpoch(t, func(w http.ResponseWriter, r *http.Request) {
		defer close(exited)
		fmt.Fprintln(w, `{"step":0,"finish":"","message":"partial"}`)
		<-r.Context().Done()
		close(retire)
		select {
		case <-release:
		case <-ctx.Done():
		}
	})
	e.in <- visualCommand{Op: "observe", Frame: 10, Payload: data}
	e.want("observed", 0, 10)
	e.in <- visualCommand{Op: "next", ID: 11, Frame: 10, Payload: json.RawMessage("{}")}
	e.want("accepted", 11, 10)
	e.want("step", 11, 10)
	e.in <- visualCommand{Op: "next", ID: 12, Frame: 10, Payload: json.RawMessage("{}")}
	e.want("discard", 11, 10)
	e.want("accepted", 12, 10)
	e.in <- visualCommand{Op: "forget"}
	e.in <- visualCommand{Op: "observe", Frame: 11, Payload: data}
	e.want("discard", 12, 10)
	select {
	case <-retire:
	case <-time.After(time.Second):
		t.Fatal("worker ignored cancellation")
	}
	select {
	case msg := <-e.out:
		t.Fatalf("ack before drain: %s", msg.Event)
	case <-time.After(10 * time.Millisecond):
	}
	close(release)
	e.want("forgotten", 12, 10)
	select {
	case <-exited:
	default:
		t.Fatal("worker remained active after fence")
	}
	e.want("observed", 0, 11)
	e.in <- visualCommand{Op: "end"}
	e.want("bye", 0, 0)
}

func TestVisualForgetClearsJournal(t *testing.T) {
	_, data, _ := observationData(t, 17)
	inventory := make(chan int, 4)
	e := startEpoch(t, func(w http.ResponseWriter, r *http.Request) {
		j, _ := r.Context().Value(visualHistoryKey{}).(visualJournal)
		inventory <- len(j.rows)
		fmt.Fprintln(w, `{"step":0,"finish":"eos","eos":true,"message":"WAIT","tokens":70}`)
	})
	for i, count := range []int{0, 1, 0} {
		if i == 2 {
			e.in <- visualCommand{Op: "forget"}
			e.want("forgotten", 2, 2)
		}
		id := uint64(i + 1)
		e.in <- visualCommand{Op: "observe", Frame: id, Payload: data}
		e.want("observed", 0, id)
		e.in <- visualCommand{Op: "next", ID: id, Frame: id, Payload: json.RawMessage(`{"kind":"inkling2","scope":"test","depth":1}`)}
		e.want("accepted", id, id)
		e.want("result", id, id)
		if got := <-inventory; got != count {
			t.Fatalf("step %d got %d entries, want %d", i, got, count)
		}
	}
}

func TestVisualForgetHeld(t *testing.T) {
	_, data, _ := observationData(t, 1)
	e := startEpoch(t, func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintln(w, `{"step":0,"finish":"stop","message":"private"}`)
	})
	e.in <- visualCommand{Op: "observe", Frame: 23, Payload: data}
	e.want("observed", 0, 23)
	p := json.RawMessage(`{"Prompt":"draft"}`)
	e.in <- visualCommand{Op: "stage", ID: 13, Frame: 23, Payload: p}
	e.want("accepted", 13, 23)
	e.want("staged", 13, 23)
	e.in <- visualCommand{Op: "forget"}
	e.want("discard", 13, 23)
	e.want("forgotten", 13, 23)
	e.in <- visualCommand{Op: "observe", Frame: 24, Payload: data}
	e.want("observed", 0, 24)
	e.in <- visualCommand{Op: "commit", ID: 13, Frame: 24, Payload: p}
	e.want("conflict", 13, 24)
}
