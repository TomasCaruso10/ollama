package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"slices"
	"testing"
	"time"
)

func TestVisualChangesChain(t *testing.T) {
	var rev visualRevision
	const raw = `{"kind":"inkling2","changes":2}`
	cmd := visualCommand{providerKind: inklingVisualKind, Op: "next", ID: 1, Frame: 1, Payload: []byte(raw)}
	for i := uint64(1); i < 11; i++ {
		cmd.pinned = visualObservation{id: i, jpeg: []byte{byte(i)}}
		frozen := cmd.changes.frames()
		rev.begin(cmd)
		rev.record(visualUpdate{Event: "step", ID: i, Body: []byte(`{"token":9,"step":0}`)})
		next := visualCommand{providerKind: inklingVisualKind, Op: "revise", Parent: i, ID: i + 1, Frame: i + 1}
		if !rev.inherit(&next) || len(next.draft) != 0 || string(next.Payload) != raw || !slices.Equal(frozen, cmd.changes.frames()) {
			t.Fatal("wrong inheritance")
		}
		want := []uint64{i}
		if i > 1 {
			want = []uint64{i - 1, i}
		}
		if !slices.Equal(next.changes.frames(), want) {
			t.Fatal(i, next.changes.frames())
		}
		cmd = next
	}
	rev.begin(visualCommand{providerKind: inklingVisualKind, Op: "next", ID: 22, Frame: 42, Payload: []byte(`{"kind":"inkling2"}`)})
	next := visualCommand{providerKind: inklingVisualKind, Op: "revise", Parent: 22, ID: 23, Frame: 43}
	if !rev.inherit(&next) || next.changes.n != 0 {
		t.Fatal("images crossed a task boundary")
	}
	for _, forbidden := range []string{`{"op":"revise","id":2,"frame":2,"parent":1,"changes":[1]}`, `{"op":"next","id":2,"frame":2,"payload":{},"earlier":1}`} {
		if _, ok := decodeVisualCommand([]byte(forbidden)); ok {
			t.Fatal("accepted forged trail")
		}
	}
}

func TestVisualChangesInvalid(t *testing.T) {
	v := visualObservation{id: 7, jpeg: []byte{42}}
	c, ok := (visualChanges{}).appendView(v, 2)
	if !ok {
		t.Fatal("missing frame")
	}
	for _, limit := range []uint8{0, 1, 2, 3, 255} {
		if _, ok := c.appendView(v, limit); ok {
			t.Fatal("accepted repeated view")
		}
	}
	next := visualObservation{id: 8, jpeg: []byte{12}}
	if _, ok := c.appendView(next, 3); ok {
		t.Fatal("over-budget")
	}
	if _, ok := c.appendView(visualObservation{id: 9}, 2); ok {
		t.Fatal("missing image")
	}
	for _, turn := range []visualTurn{{}, {Changes: 3}, {Changes: 1, Depth: 2}, {Changes: 2, history: []visualRecord{{id: 1}}}} {
		if c.valid(turn, next) {
			t.Fatal("accepted mixed or invalid history")
		}
	}
	if c.valid(visualTurn{Changes: 1}, v) {
		t.Fatal("non-increasing frame")
	}
	if !c.valid(visualTurn{Changes: 2}, next) {
		t.Fatal("valid frame rejected")
	}
}

func TestVisualChangesConfirmedOnly(t *testing.T) {
	var journal visualJournal
	for n := uint64(1); n <= 6; n++ {
		turn, cmd, ev := journalExample(t, n)
		turn.Changes, turn.Depth, turn.After = 2, 1, n-1
		for k := uint64(2); k > 0; k-- {
			sha, _, jpg := observationData(t, uint8(30+cmd.Frame-k))
			cmd.changes, _ = cmd.changes.appendView(visualObservation{id: cmd.Frame - k, sha: sha, jpeg: jpg}, 2)
		}
		prev, ok := journal.recall(turn, cmd.pinned)
		if !ok || len(prev) != min(1, int(n)-1) {
			t.Fatal("wrong window")
		}
		turn.history, turn.earlier = prev, cmd.changes
		_, views, err := turn.messages(cmd.pinned)
		if err != nil || len(views) != 3*(len(prev)+1) {
			t.Fatal("wrong media", err)
		}
		for i, item := range views {
			if item.id != 10*n-2+uint64(i%3)-uint64((len(views)-1-i)/3)*10 {
				t.Fatal("out of order", i, item.id)
			}
		}
		if len(prev) > 0 {
			foreign := turn
			foreign.Scope = "foreign"
			if _, match := journal.recall(foreign, cmd.pinned); match {
				t.Fatal("crossed intent")
			}
			foreign = turn
			foreign.Changes = 1
			if _, match := journal.recall(foreign, cmd.pinned); match {
				t.Fatal("changed policy")
			}
			bad := turn
			bad.earlier.views[0].id = prev[0].observation.id
			if _, _, e := bad.messages(cmd.pinned); e == nil {
				t.Fatal("replayed prior frame")
			}
		}
		cmd.Payload, _ = json.Marshal(turn)
		journal.publish(cmd, ev)
	}
	journal.revoke(6)
	if len(journal.rows) > 0 {
		t.Fatal("recalled revoked turn")
	}
}

func TestVisualChangesAnchor(t *testing.T) {
	var journal visualJournal
	for n := uint64(1); n <= 10; n++ {
		turn, cmd, ev := journalExample(t, n)
		turn.Changes, turn.Anchor, turn.After = 2, true, n-1
		for k := uint64(2); k > 0; k-- {
			sha, _, jpg := observationData(t, uint8(30+cmd.Frame-k))
			cmd.changes, _ = cmd.changes.appendView(visualObservation{id: cmd.Frame - k, sha: sha, jpeg: jpg}, 2)
		}
		prev, ok := journal.recall(turn, cmd.pinned)
		if !ok || len(prev) != min(2, int(n)-1) {
			t.Fatal("wrong retention")
		}
		turn.history, turn.earlier = prev, cmd.changes
		_, views, err := turn.messages(cmd.pinned)
		if err != nil || len(views) != 3*(len(prev)+1) || len(views) > 9 || views[0].id != 8 {
			t.Fatal("lost first cue", err)
		}
		for i, item := range views {
			if i > 0 && views[i-1].id >= item.id {
				t.Fatal("reordered images")
			}
		}
		rendered, _, err := turn.render(cmd.pinned)
		if err != nil || len(rendered.Media) != len(views) {
			t.Fatal("incomplete model input", err)
		}
		for i, m := range rendered.Media {
			if !bytes.Equal(m.Data, views[i].jpeg) {
				t.Fatal("wrong observation")
			}
		}
		if len(prev) > 1 {
			bad := turn
			bad.history = slices.Clone(turn.history)
			bad.history[1].changes.views[0].id = turn.history[0].observation.id
			if _, _, err = bad.messages(cmd.pinned); err == nil {
				t.Fatal("overlapping history")
			}
		}
		cmd.Payload, _ = json.Marshal(turn)
		journal.publish(cmd, ev)
	}
	journal.revoke(1)
	if len(journal.rows) != 0 {
		t.Fatal("past observation survived revocation")
	}
}

func TestVisualChangesDuringDecode(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
	defer cancel()
	in, out := make(chan visualCommand, 32), make(chan visualUpdate, 32)
	done := make(chan struct{})
	const question = `{"kind":"inkling2","text":"Describe changes","field":"action","effort":"minimal","budget":50,"changes":2}`
	frames := make([][]byte, 5)
	payloads := make([][]byte, 5)
	for f := 1; f <= 4; f++ {
		_, payloads[f], frames[f] = observationData(t, byte(f*50))
	}
	engine := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		item := r.Context().Value(visualFrameKey{}).(visualObservation)
		var request CompletionRequest
		n := min(int(item.id), 3)
		if json.NewDecoder(r.Body).Decode(&request) != nil || len(request.Media) != n {
			t.Error("wrong image count")
			return
		}
		for j, m := range request.Media {
			if !bytes.Equal(frames[int(item.id)-n+j+1], m.Data) {
				t.Error("visual order changed")
				return
			}
		}
		write := json.NewEncoder(w).Encode
		for _, s := range []string{"<|message_model|>", "<|content_thinking|>", "omit-me", "<|end_message|>", "<|message_model|><|content_text|>"} {
			_ = write(CompletionResponse{Content: s})
		}
		if item.id < 4 {
			<-r.Context().Done()
			return
		}
		_ = write(CompletionResponse{Content: `{"action":"WAIT"}`})
		_ = write(CompletionResponse{Done: true, EvalCount: 6})
	})
	go func() {
		defer close(done)
		serveVisualSession(ctx, in, func(v visualUpdate) bool { out <- v; return true }, inklingVisualProvider(engine))
	}()
	get := func(event string, id uint64) visualUpdate {
		t.Helper()
		select {
		case v := <-out:
			if v.Event != event || v.ID != id || bytes.Contains(v.Body, []byte("omit-me")) {
				t.Fatalf("%v, want %s %d", v, event, id)
			}
			return v
		case <-ctx.Done():
			t.Fatal(ctx.Err())
		}
		return visualUpdate{}
	}
	for i := uint64(1); i <= 4; i++ {
		in <- visualCommand{Op: "observe", Frame: i, Payload: payloads[i]}
		get("observed", 0)
		if i == 1 {
			in <- visualCommand{providerKind: inklingVisualKind, Op: "next", ID: i, Frame: i, Payload: []byte(question)}
		} else {
			in <- visualCommand{providerKind: inklingVisualKind, Op: "revise", ID: i, Parent: i - 1, Frame: i}
			get("discard", i-1)
		}
		get("accepted", i)
		get("step", i)
	}
	var response struct {
		Changes []uint64
		Message string
	}
	if json.Unmarshal(get("result", 4).Body, &response) != nil || response.Message != "WAIT" || !slices.Equal(response.Changes, []uint64{2, 3}) {
		t.Fatal("wrong trace", response)
	}
	in <- visualCommand{Op: "end"}
	get("bye", 0)
	<-done
}
