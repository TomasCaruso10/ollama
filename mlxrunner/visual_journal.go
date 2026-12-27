package mlxrunner

import (
	"context"
	"encoding/json"
	"errors"
	"strings"

	"github.com/ollama/ollama/api"
)

// The journal belongs to one duplex stream, not to a worker, model or global
// cache. An entry is a published answer, not a statement that input was sent.
// Only the owner of the physical input can acknowledge it by naming its ticket
// on the following turn. Untagged turns never receive or retain images here.
const maxVisualHistory = 2

type visualRecord struct {
	id          uint64
	first       uint64
	tokens      int
	gap         bool
	observation visualObservation
	changes     visualChanges
	text        string
	message     string
}

type visualJournal struct {
	kind, scope, system, field, effort string
	depth                              uint8
	anchor                             bool
	changes                            uint8
	rows                               []visualRecord
}

type visualHistoryKey struct{}

// One worker at a time. Snapshots passed to a decoder are immutable, even when
// the connection abandons the worker and the next turn starts a new segment.
func (j visualJournal) with(ctx context.Context) context.Context {
	return context.WithValue(ctx, visualHistoryKey{}, j)
}

func (j visualJournal) recall(t visualTurn, v visualObservation) ([]visualRecord, bool) {
	if t.Changes > maxVisualChanges || (t.Changes > 0 && t.Depth > 1 && !t.Anchor) || (t.After != 0 && j.changes != t.Changes) {
		return nil, false
	}
	if t.Anchor && t.Depth != 2 {
		return nil, false
	}
	if t.Depth == 0 {
		return nil, t.Scope == "" && t.After == 0
	}
	if t.Depth > maxVisualHistory || len(t.Scope) < 1 || len(t.Scope) > 96 {
		return nil, false
	}
	if t.After == 0 {
		return nil, true
	}
	if t.Kind != j.kind || t.Scope != j.scope || t.System != j.system || t.Field != j.field || t.Effort != j.effort || t.Depth != j.depth || t.Anchor != j.anchor || len(j.rows) == 0 {
		return nil, false
	}
	last := j.rows[len(j.rows)-1]
	return j.rows, last.id == t.After && last.observation.id < v.id
}

func (j *visualJournal) publish(cmd visualCommand, ev visualUpdate) {
	prev := *j
	*j = visualJournal{}
	if ev.Event != "result" || ev.ID != cmd.ID || ev.Frame != cmd.Frame || cmd.pinned.id != cmd.Frame || len(cmd.pinned.jpeg) == 0 || (cmd.Op != "next" && cmd.Op != "revise") || len(cmd.Payload) > 256<<10 {
		return
	}
	var turn visualTurn
	if json.Unmarshal(cmd.Payload, &turn) != nil || !cmd.acceptsKind(turn.Kind) || turn.Depth == 0 {
		return
	}
	var final struct {
		Finish  string
		Message *string
		EOS     bool
		Tokens  int
	}
	if json.Unmarshal(ev.Body, &final) != nil || final.Finish != "eos" || !final.EOS || final.Message == nil || len(*final.Message) > 1024 || strings.Contains(*final.Message, "<|") {
		return
	}
	prior, ok := prev.recall(turn, cmd.pinned)
	if !ok {
		return
	}
	turn.history = prior
	if !cmd.changes.valid(turn, cmd.pinned) {
		return
	}
	// Only a real extension can preserve a decoder's earlier batch widths.
	// Once the first observation is evicted the next prefix is a different
	// history, even if two screen captures happen to be identical.
	first := ev.ID
	if len(prior) > 0 {
		first = prior[0].id
	}
	// Anchored mode keeps the first and most recent observations of
	// this user intent. The latter was evaluated after a different
	// interior observation: its token count is NOT an offset into the
	// next context. Preserve just the original prefix in this case.
	gap := false
	if len(prior) >= int(turn.Depth) {
		if turn.Anchor {
			prior, gap = prior[:1], true
		} else {
			prior = prior[1:]
		}
	}
	rows := make([]visualRecord, 0, len(prior)+1)
	rows = append(rows, prior...)
	rows = append(rows, visualRecord{id: ev.ID, first: first, gap: gap, tokens: final.Tokens, observation: cmd.pinned, changes: cmd.changes, text: turn.Text, message: *final.Message})
	*j = visualJournal{kind: turn.Kind, scope: turn.Scope, system: turn.System, field: turn.Field, effort: turn.Effort, depth: turn.Depth, anchor: turn.Anchor, changes: turn.Changes, rows: rows}
}

type historyEnds [maxVisualHistory]int
type historyEndsKey struct{}

func journalEnds(prior []visualRecord) historyEnds {
	var limits historyEnds
	if len(prior) > len(limits) {
		return limits
	}
	last := 0
	for k, r := range prior {
		if r.gap {
			return limits
		}
		if r.first != prior[0].id || r.tokens <= last || r.tokens < 5 || r.tokens > 1<<20 {
			return historyEnds{}
		}
		limits[k] = r.tokens
		last = r.tokens
	}
	return limits
}

func (j *visualJournal) revoke(id uint64) {
	for _, row := range j.rows {
		if row.id == id {
			*j = visualJournal{}
			return
		}
	}
}

func (t visualTurn) messages(v visualObservation) ([]api.Message, []visualObservation, error) {
	if !t.earlier.valid(t, v) {
		return nil, nil, errors.New("invalid visual transition")
	}
	if len(t.history) > maxVisualHistory {
		return nil, nil, errors.New("observation budget exceeded")
	}
	messages := []api.Message{{Role: "system", Content: t.System}}
	var views []visualObservation
	emit := func(c visualChanges) {
		for _, item := range c.views[:c.n] {
			messages = append(messages, api.Message{Role: "user", Images: []api.ImageData{item.jpeg}})
			views = append(views, item)
		}
	}
	for _, r := range t.history {
		if !r.changes.valid(visualTurn{Changes: t.Changes}, r.observation) {
			return nil, nil, errors.New("invalid preceding observations")
		}
		emit(r.changes)
		if strings.Contains(r.message, "<|") || strings.Contains(r.text, "<|") || r.observation.id >= v.id || len(r.observation.jpeg) == 0 {
			return nil, nil, errors.New("invalid observation history")
		}
		// Canonical public string field only. No hidden tokens, sampler state or
		// previous unverified partials are serialized as assistant history.
		answer, err := json.Marshal(map[string]string{t.Field: r.message})
		if err != nil {
			return nil, nil, err
		}
		messages = append(messages, api.Message{Role: "user", Images: []api.ImageData{r.observation.jpeg}}, api.Message{Role: "user", Content: r.text}, api.Message{Role: "assistant", Content: string(answer)})
		views = append(views, r.observation)
	}
	emit(t.earlier)
	messages = append(messages, api.Message{Role: "user", Images: []api.ImageData{v.jpeg}}, api.Message{Role: "user", Content: t.Text})
	return messages, append(views, v), nil
}
