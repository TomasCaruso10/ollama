package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func journalExample(t *testing.T, index uint64) (visualTurn, visualCommand, visualUpdate) {
	t.Helper()
	sha, _, bits := observationData(t, uint8(index)+20)
	turn := visualTurn{Kind: "inkling2", Scope: "screen-one", Depth: 2, Field: "action", System: "Observe", Text: fmt.Sprintf("view %d [img-1]", index), Effort: "low", Budget: 80}
	cmd := visualCommand{providerKind: inklingVisualKind, ID: index, Frame: index * 10, Op: "next", pinned: visualObservation{id: index * 10, sha: sha, jpeg: bits}}
	cmd.Payload, _ = json.Marshal(turn)
	body, _ := json.Marshal(map[string]any{"finish": "eos", "eos": true, "message": fmt.Sprintf("TYPE wrong%d", index), "other": "not retained"})
	return turn, cmd, visualUpdate{Event: "result", ID: index, Frame: index * 10, Body: body}
}

func TestVisualJournalWindow(t *testing.T) {
	var journal visualJournal
	for k := uint64(1); k <= 6; k++ {
		turn, cmd, ev := journalExample(t, k)
		turn.After = k - 1
		prior, ok := journal.recall(turn, cmd.pinned)
		if !ok || len(prior) != min(2, int(k)-1) {
			t.Fatal("unexpected history window", k)
		}
		turn.history = prior
		req, _, err := turn.render(cmd.pinned)
		if err != nil || len(req.Media) != 1+len(prior) {
			t.Fatal("incorrect media", err)
		}
		for i, item := range req.Media {
			if len(item.TagOffsets) != 1 || item.ID != i || !strings.HasPrefix(req.Prompt[item.TagOffsets[0]:], fmt.Sprintf("[img-%d]", i)) {
				t.Fatal("incorrect tag", i)
			}
			if i < len(prior) && (!bytes.Equal(item.Data, prior[i].observation.jpeg) || !strings.Contains(req.Prompt, prior[i].message)) {
				t.Fatal("wrong action or view")
			}
		}
		if strings.Contains(req.Prompt, "not retained") || strings.Contains(req.Prompt, fmt.Sprintf("wrong%d", k)) {
			t.Fatal("leaked unobserved output")
		}
		cmd.Payload, _ = json.Marshal(turn)
		journal.publish(cmd, ev)
		if len(journal.rows) != min(int(k), 2) {
			t.Fatal("wrong retention", k)
		}
	}
	old := journal
	journal.revoke(5)
	if len(journal.rows) != 0 || len(old.rows) != 2 {
		t.Fatal("revocation not isolated")
	}
}

func TestVisualJournalAnchor(t *testing.T) {
	var j visualJournal
	for k := uint64(1); k <= 12; k++ {
		turn, cmd, ev := journalExample(t, k)
		turn.After, turn.Anchor = k-1, true
		rows, ok := j.recall(turn, cmd.pinned)
		if !ok || len(rows) != min(2, int(k)-1) {
			t.Fatal("unconfirmed history", k)
		}
		if k > 1 {
			for _, depth := range []uint8{0, 1, 3} {
				bad := turn
				bad.Depth = depth
				bad.After = 0
				if _, ok := j.recall(bad, cmd.pinned); ok {
					t.Fatal("invalid anchor depth", depth)
				}
			}
			bad := turn
			bad.Anchor = false
			if _, ok := j.recall(bad, cmd.pinned); ok {
				t.Fatal("changed history policy")
			}
			if rows[0].id != 1 || rows[len(rows)-1].id != k-1 {
				t.Fatal("not first/latest", k)
			}
			want := historyEnds{100, 0}
			if k == 3 {
				want[1] = 200
			}
			if got := journalEnds(rows); got != want {
				t.Fatal("invalid reuse", k, got)
			}
		}
		turn.history = rows
		req, _, err := turn.render(cmd.pinned)
		if err != nil || len(req.Media) != 1+len(rows) {
			t.Fatal("wrong size", err)
		}
		if k > 3 && strings.Contains(req.Prompt, "view 2 ") {
			t.Fatal("evicted view reached model")
		}
		cmd.Payload, _ = json.Marshal(turn)
		ev.Body, _ = json.Marshal(map[string]any{"finish": "eos", "eos": true, "message": fmt.Sprint(k), "tokens": min(300, k*100)})
		j.publish(cmd, ev)
	}
	if len(j.rows) != 2 || j.rows[0].id != 1 || j.rows[1].id != 12 {
		t.Fatal("unbounded anchor")
	}
	j.revoke(1)
	if len(j.rows) != 0 {
		t.Fatal("anchor survived revocation")
	}
}

func TestVisualAnchorOnlyTheFirstBoundary(t *testing.T) {
	items := []mediaItem{{pos: 20, length: 50, turnEnd: 100}, {pos: 135, length: 28}, {pos: 208, length: 74}}
	got := addVisualBoundaries(nil, items, 300)
	if len(got) == 0 {
		t.Fatal("no prefix boundary")
	}
	for _, off := range got {
		if off > 100 || off < 70 {
			t.Fatal("unexpected boundary", off)
		}
	}
	items[0].turnEnd = 180
	if got := addVisualBoundaries(nil, items, 300); len(got) > 0 {
		t.Fatal("anchor crosses another view")
	}
}

func TestVisualJournalIdentity(t *testing.T) {
	_, first, reply := journalExample(t, 1)
	second, cmd, _ := journalExample(t, 2)
	second.After = 1
	var j, other visualJournal
	j.publish(first, reply)
	if _, ok := other.recall(second, cmd.pinned); ok {
		t.Fatal("crossed stream boundary")
	}
	if _, ok := j.recall(second, first.pinned); ok {
		t.Fatal("replayed observation")
	}
	for _, f := range []func(*visualTurn){
		func(s *visualTurn) { s.Kind = "other" },
		func(s *visualTurn) { s.Scope = "screen-two" },
		func(s *visualTurn) { s.Depth = 3 },
		func(s *visualTurn) { s.After = 17 },
		func(s *visualTurn) { s.Effort = "none" },
		func(s *visualTurn) { s.System = "replaced" },
		func(s *visualTurn) { s.Field = "note" },
	} {
		bad := second
		f(&bad)
		if _, ok := j.recall(bad, cmd.pinned); ok {
			t.Fatal("accepted mismatch")
		}
	}
	second.After = 0
	if history, ok := j.recall(second, cmd.pinned); !ok || len(history) > 0 {
		t.Fatal("unsolicited history")
	}
	second.After = 1
	for _, f := range []func(*visualCommand, *visualUpdate){
		func(c *visualCommand, r *visualUpdate) { r.Event = "discard" },
		func(c *visualCommand, r *visualUpdate) { r.Event = "step" },
		func(c *visualCommand, r *visualUpdate) { r.Body = []byte(`{"finish":"length"}`) },
		func(c *visualCommand, r *visualUpdate) {
			r.Body = []byte(`{"finish":"eos","eos":true,"message":"<|invalid|>"}`)
		},
		func(c *visualCommand, r *visualUpdate) { r.ID++ },
		func(c *visualCommand, r *visualUpdate) { c.Op = "stage" },
		func(c *visualCommand, r *visualUpdate) { c.pinned.id++ },
	} {
		altered, out := first, reply
		f(&altered, &out)
		j.publish(altered, out)
		if _, ok := j.recall(second, cmd.pinned); ok {
			t.Fatal("accepted missing final")
		}
	}
}

func TestVisualJournalRender(t *testing.T) {
	_, first, reply := journalExample(t, 1)
	second, cmd, _ := journalExample(t, 2)
	second.After = 1
	var j visualJournal
	j.publish(first, reply)
	calls := 0
	h := inklingVisualProvider(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls++
		var p CompletionRequest
		if json.NewDecoder(r.Body).Decode(&p) != nil || len(p.Media) != 2 || !bytes.Equal(p.Media[0].Data, first.pinned.jpeg) || !bytes.Equal(p.Media[1].Data, cmd.pinned.jpeg) {
			t.Fatal("views missing")
		}
		if !strings.Contains(p.Prompt, "TYPE wrong1") || strings.Contains(p.Prompt, "not retained") {
			t.Fatal("incorrect replay")
		}
		for _, item := range []string{"<|message_model|>", "<|content_text|>", `{"action":"DONE"}`} {
			_ = json.NewEncoder(w).Encode(CompletionResponse{Content: item})
		}
		_ = json.NewEncoder(w).Encode(CompletionResponse{Done: true})
	}))
	for _, ok := range []bool{false, true} {
		ctx := withVisualFrame(context.Background(), cmd.pinned)
		if ok {
			ctx = j.with(ctx)
		}
		body, _ := json.Marshal(second)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequestWithContext(ctx, "POST", "/", bytes.NewReader(body)))
		if !ok && w.Code != 409 {
			t.Fatal("accepted unknown context")
		}
		if ok && (w.Code != 200 || !strings.Contains(w.Body.String(), `"memory":[[1,10]]`) || !strings.Contains(w.Body.String(), `"message":"DONE"`)) {
			t.Fatal("missing provenance", w.Code, w.Body.String())
		}
	}
	if calls != 1 {
		t.Fatal("mismatched inference count")
	}
}
