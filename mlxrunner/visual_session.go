package mlxrunner

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"time"
)

// A connection owns a monotonically ordered stream of provisional results.
// The single writer is the publication fence. It never sends a completed
// result after acknowledging its replacement, even if cancellation of
// underlying GPU work is delayed. No model or action vocabulary lives here.
//
// The existing handler is used verbatim with its own gate, media limits,
// context-aware scheduler and MLX caches. Only an opt-in loopback runner
// exposing /v1/vision/next also exposes this endpoint.
const sessionMaxLine = (8 << 20) + 256

type visualCommand struct {
	Op           string          `json:"op"`
	ID           uint64          `json:"id"`
	Parent       uint64          `json:"parent,omitempty"`
	Frame        uint64          `json:"frame,omitempty"`
	Payload      json.RawMessage `json:"payload,omitempty"`
	providerKind string          // runner binding, never decoded from JSON
	pinned       visualObservation
	changes      visualChanges
	draft        []int32
}

func (cmd visualCommand) acceptsKind(kind string) bool {
	return kind != "" && kind == cmd.providerKind
}

type visualUpdate struct {
	Event  string          `json:"event"`
	ID     uint64          `json:"id,omitempty"`
	Frame  uint64          `json:"frame,omitempty"`
	SHA    string          `json:"sha256,omitempty"`
	Status int             `json:"status,omitempty"`
	Body   json.RawMessage `json:"body,omitempty"`
}

func decodeVisualCommand(line []byte) (visualCommand, bool) {
	var cmd visualCommand
	dec := json.NewDecoder(bytes.NewReader(line))
	dec.DisallowUnknownFields()
	if dec.Decode(&cmd) != nil || dec.Decode(new(any)) != io.EOF {
		return cmd, false
	}
	if cmd.Op == "revise" {
		return cmd, cmd.ID > cmd.Parent && cmd.Parent > 0 && cmd.Frame > 0 && len(cmd.Payload) == 0
	}
	if cmd.Parent != 0 {
		return cmd, false
	}
	switch cmd.Op {
	case "stage", "commit":
		return cmd, cmd.Frame != 0 && cmd.ID != 0 && len(cmd.Payload) > 1 && len(cmd.Payload) <= 256<<10 && cmd.Payload[0] == '{'
	case "observe":
		return cmd, cmd.Frame > 0 && cmd.ID == 0 && len(cmd.Payload) > 1 && len(cmd.Payload) <= 2<<20 && cmd.Payload[0] == '{'
	case "next":
		return cmd, cmd.ID > 0 && len(cmd.Payload) > 1 && len(cmd.Payload) <= 8<<20 && cmd.Payload[0] == '{'
	case "cancel":
		return cmd, cmd.ID > 0 && cmd.Frame == 0 && len(cmd.Payload) == 0
	case "end", "forget":
		return cmd, cmd.ID == 0 && cmd.Frame == 0 && len(cmd.Payload) == 0
	}
	return cmd, false
}

// The raw step endpoint retains its original wire vocabulary.
func visualSession(decision http.Handler) http.HandlerFunc {
	return visualSessionFor(inklingVisualKind, decision)
}

func visualSessionFor(kind string, decision http.Handler) http.HandlerFunc {
	gate := make(chan struct{}, 2)
	return func(w http.ResponseWriter, r *http.Request) {
		select {
		case gate <- struct{}{}:
			defer func() { <-gate }()
		default:
			http.Error(w, "no available visual session", http.StatusTooManyRequests)
			return
		}
		rc := http.NewResponseController(w)
		if r.ProtoMajor == 1 && rc.EnableFullDuplex() != nil {
			http.Error(w, "bidirectional transport required", http.StatusHTTPVersionNotSupported)
			return
		}
		w.Header().Set("Content-Type", "application/x-ndjson")
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Ollama-Visual-Forget", "1")
		w.Header().Set("Connection", "close")
		ctx, cancel := context.WithCancel(r.Context())
		ctx = visualWindowContext(w, r, ctx)
		if r.Header.Get("X-Ollama-Visual-Rewind") == "1" {
			w.Header().Set("X-Ollama-Visual-Rewind", "1")
			ctx = context.WithValue(ctx, visualRewindKey{}, true)
		}
		commands := make(chan visualCommand)
		readerDone := make(chan struct{})
		go func() {
			defer close(readerDone)
			defer close(commands)
			s := bufio.NewScanner(r.Body)
			s.Buffer(make([]byte, 64<<10), sessionMaxLine)
			for {
				_ = rc.SetReadDeadline(time.Now().Add(90 * time.Second))
				if !s.Scan() {
					return
				}
				cmd, ok := decodeVisualCommand(s.Bytes())
				if !ok {
					cmd = visualCommand{Op: "invalid"}
				}
				select {
				case commands <- cmd:
				case <-ctx.Done():
					return
				}
				if !ok || cmd.Op == "end" {
					return
				}
			}
		}()
		defer func() {
			cancel()
			_ = rc.SetReadDeadline(time.Now())
			_ = r.Body.Close()
			<-readerDone
		}()
		encoder := json.NewEncoder(w)
		send := func(ev visualUpdate) bool {
			_ = rc.SetWriteDeadline(time.Now().Add(8 * time.Second))
			return encoder.Encode(ev) == nil && rc.Flush() == nil
		}
		if send(visualUpdate{Event: "ready"}) {
			serveVisualSessionFor(kind, ctx, commands, send, decision)
		}
	}
}

func serveVisualSessionFor(kind string, parent context.Context, commands <-chan visualCommand, send func(visualUpdate) bool, decision http.Handler) {
	ctx, stop := context.WithCancel(parent)
	updates := make(chan visualUpdate)
	var running, highest uint64
	var runningFrame uint64
	var revision visualRevision
	var views visualFrames
	var window visualWindow
	windowed, _ := parent.Value(visualWindowKey{}).(bool)
	var journal visualJournal
	var rewind visualRewind
	canRewind, _ := parent.Value(visualRewindKey{}).(bool)
	var current visualCommand
	var held *visualHold
	var pending *visualCommand
	var interrupt context.CancelFunc
	var workerDone chan struct{}
	var retired bool
	var clearing bool
	defer func() {
		stop()
		if workerDone != nil {
			<-workerDone
		}
	}()
	abandon := func(id uint64) bool {
		if held != nil && (id == 0 || id == held.id) {
			old := held
			held = nil
			// Completed unpublished work no longer has a worker to interrupt.
			if old.done && !send(visualUpdate{Event: "discard", ID: old.id, Frame: old.frame}) {
				return false
			}
		}
		if running != 0 && !retired && (id == 0 || id == running) {
			interrupt()
			retired = true
			if !send(visualUpdate{Event: "discard", ID: running, Frame: runningFrame}) {
				return false
			}
		}
		if pending != nil && (id == 0 || id == pending.ID) {
			old, frame := pending.ID, pending.Frame
			pending = nil
			if !send(visualUpdate{Event: "discard", ID: old, Frame: frame}) {
				return false
			}
		}
		return true
	}
	for {
		if clearing && running == 0 {
			// A barrier is not an acknowledgement of GPU zeroization. Drop
			// this stream's addressable frames, staged work and history, but
			// keep monotonic high-water marks. No ID or prior compressed
			// frame becomes valid again in the next desktop epoch.
			views = visualFrames{last: views.last}
			window.floor = views.last
			journal = visualJournal{}
			rewind = visualRewind{}
			current = visualCommand{}
			revision = visualRevision{}
			held, pending, interrupt = nil, nil, nil
			runningFrame, retired, clearing = 0, false, false
			if !send(visualUpdate{Event: "forgotten", ID: highest, Frame: views.last}) {
				return
			}
		}
		if running == 0 && pending != nil {
			cmd := *pending
			pending = nil
			running, retired = cmd.ID, false
			runningFrame = cmd.Frame
			current = cmd
			revision.begin(cmd)
			var job context.Context
			job, interrupt = context.WithCancel(ctx)
			if cmd.Op != "stage" {
				job = journal.with(job)
				job = cmd.changes.with(job)
			}
			workerDone = make(chan struct{})
			go func(done chan struct{}, cancelJob context.CancelFunc) {
				defer close(done)
				// Own the per-job context even if the stream exits while
				// publishing. The session can still stop the job earlier.
				defer cancelJob()
				state := withVisualDraft(withVisualFrame(job, cmd.pinned), cmd.draft)
				reply := runVisualJob(state, decision, cmd, updates)
				select {
				case updates <- reply:
				case <-ctx.Done():
				}
			}(workerDone, interrupt)
		}
		incoming := commands
		if clearing {
			// Drain the retired worker first. Commands after the barrier
			// must not overtake it, even on a pipelined connection.
			incoming = nil
		}
		select {
		case <-ctx.Done():
			return
		case cmd, ok := <-incoming:
			if !ok {
				return
			} // Unexpected half-close must not commit pending work.
			cmd.providerKind = kind
			if windowed && (cmd.Op == "stage" || cmd.Op == "commit" || cmd.Op == "revise" || (cmd.Op == "next" && !window.bind(&cmd, &views))) {
				send(visualUpdate{Event: "invalid", ID: cmd.ID, Frame: cmd.Frame})
				return
			}
			switch {
			case cmd.Op == "forget":
				if !abandon(0) {
					return
				}
				clearing = true
			case cmd.Op == "observe":
				view, valid := views.observe(cmd.Frame, cmd.Payload)
				if !valid {
					send(visualUpdate{Event: "invalid", Frame: cmd.Frame})
					return
				}
				if held != nil && held.sha != view.sha && !abandon(held.id) {
					return
				}
				if !send(visualUpdate{Event: "observed", Frame: view.id, SHA: view.sha}) {
					return
				}
			case cmd.Op == "commit":
				latest, valid := views.get(views.last)
				if !valid || !held.matches(cmd, latest) {
					if (held != nil && held.id == cmd.ID && !abandon(cmd.ID)) || !send(visualUpdate{Event: "conflict", ID: cmd.ID, Frame: cmd.Frame, Status: http.StatusConflict}) {
						return
					}
					continue
				}
				if !held.publish(latest, send) {
					return
				}
				held = nil
			case (cmd.Op == "next" || cmd.Op == "revise" || cmd.Op == "stage") && cmd.ID > highest:
				if cmd.Op == "revise" {
					source := &revision
					if pending != nil {
						// A pending job hasn't published any tokens; retain only its prompt.
						source = &visualRevision{}
						source.begin(*pending)
					}
					if held != nil || (pending == nil && (running == 0 || retired)) || !source.inherit(&cmd) {
						// The old result may already be on the wire. Never claim it
						// was revoked or silently revise a different request.
						highest = cmd.ID
						if !send(visualUpdate{Event: "conflict", ID: cmd.ID, Frame: cmd.Frame, Status: http.StatusConflict}) {
							return
						}
						continue
					}
				}
				if cmd.Frame != 0 {
					pinned, present := views.get(cmd.Frame)
					if !present || (cmd.Op == "stage" && cmd.Frame != views.last) {
						send(visualUpdate{Event: "invalid", ID: cmd.ID, Frame: cmd.Frame})
						return
					}
					cmd.pinned = pinned
				}
				if !abandon(0) {
					return
				}
				highest = cmd.ID
				rewind = visualRewind{}
				pending = &cmd
				if cmd.Op == "stage" {
					held = newVisualHold(cmd)
				}
				if !send(visualUpdate{Event: "accepted", ID: cmd.ID, Frame: cmd.Frame}) {
					return
				}
			case cmd.Op == "cancel" && cmd.ID <= highest:
				rewind.cancel(&journal, cmd.ID)
				if !abandon(cmd.ID) || !send(visualUpdate{Event: "cancel_ack", ID: cmd.ID}) {
					return
				}
			case cmd.Op == "end":
				if abandon(0) {
					send(visualUpdate{Event: "bye"})
				}
				return
			default:
				send(visualUpdate{Event: "invalid", ID: cmd.ID})
				return
			}
		case ev := <-updates:
			if ev.ID != running {
				return
			}
			ev.Frame = runningFrame
			if !retired {
				if held != nil {
					if !held.collect(ev, send) {
						return
					}
				} else if !send(ev) {
					return
				}
			}
			if ev.Event == "step" && !retired {
				revision.record(ev)
			}
			if ev.Event != "step" {
				if !retired {
					if canRewind {
						rewind.remember(journal, current, ev)
					}
					journal.publish(current, ev)
				}
				current = visualCommand{}
				interrupt()
				<-workerDone
				workerDone = nil
				running = 0
				revision = visualRevision{}
			}
		}
	}
}

// Relay only complete JSON records from the original handler. Terminal
// records are retained until the handler returns, to distinguish an actual
// terminator from a transport close, empty body or evaluation error.
type visualRelay struct {
	ctx    context.Context
	header http.Header
	status int
	id     uint64
	out    chan<- visualUpdate
	buf    []byte
	final  json.RawMessage
	broken bool
}

func (w *visualRelay) Header() http.Header { return w.header }
func (w *visualRelay) WriteHeader(s int) {
	if w.status == 0 {
		w.status = s
	}
}
func (w *visualRelay) Flush() {}
func (w *visualRelay) Write(p []byte) (int, error) {
	if err := w.ctx.Err(); err != nil {
		return 0, err
	}
	if w.status == 0 {
		w.status = http.StatusOK
	}
	if w.status != http.StatusOK {
		return len(p), nil
	}
	if len(w.buf)+len(p) > 1<<20 {
		w.broken = true
		return 0, errors.New("oversized visual response")
	}
	w.buf = append(w.buf, p...)
	for {
		i := bytes.IndexByte(w.buf, '\n')
		if i < 0 {
			return len(p), nil
		}
		line := bytes.Clone(w.buf[:i])
		w.buf = w.buf[i+1:]
		var part struct {
			Finish *string `json:"finish"`
		}
		if w.final != nil || len(line) == 0 || line[0] != '{' || json.Unmarshal(line, &part) != nil {
			w.broken = true
			return 0, errors.New("invalid visual response")
		}
		if part.Finish == nil || *part.Finish != "" {
			w.final = line
		} else {
			select {
			case w.out <- visualUpdate{Event: "step", ID: w.id, Body: line}:
			case <-w.ctx.Done():
				return 0, w.ctx.Err()
			}
		}
	}
}

type visualTicketKey struct{}

func runVisualJob(ctx context.Context, handler http.Handler, cmd visualCommand, out chan<- visualUpdate) visualUpdate {
	ctx = context.WithValue(ctx, visualTicketKey{}, cmd.ID)
	w := &visualRelay{ctx: ctx, id: cmd.ID, out: out, header: make(http.Header)}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, "/v1/vision/next", bytes.NewReader(cmd.Payload))
	if err == nil {
		req.Header.Set("Content-Type", "application/json")
		handler.ServeHTTP(w, req)
	}
	if ctx.Err() != nil || err != nil || w.status != http.StatusOK || w.broken || len(w.buf) > 0 || w.final == nil {
		return visualUpdate{Event: "error", ID: cmd.ID, Status: w.status}
	}
	return visualUpdate{Event: "result", ID: cmd.ID, Body: w.final}
}
