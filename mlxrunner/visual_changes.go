package mlxrunner

import "context"

// Only the session event loop can pin these. A client never supplies historic
// identifiers or bytes. A revision inherits the trailing, superseded views of
// this exact prompt, never model output or a previous command's history.
// An explicitly negotiated visualWindow may instead supply a fresh ordered
// batch from the observation ring, without the native journal or revisions.
const maxVisualChanges = 2

type visualChanges struct {
	views [maxVisualChanges]visualObservation
	n     uint8
}

type visualChangesKey struct{}

func (c visualChanges) appendView(view visualObservation, limit uint8) (visualChanges, bool) {
	if limit == 0 || limit > maxVisualChanges || c.n > limit || view.id == 0 || len(view.jpeg) == 0 || len(view.jpeg) > sessionFrameMax {
		return visualChanges{}, false
	}
	if c.n > 0 && c.views[c.n-1].id >= view.id {
		return visualChanges{}, false
	}
	if c.n == limit {
		copy(c.views[:], c.views[1:])
		c.n--
	}
	c.views[c.n] = view
	c.n++
	return c, true
}

func (c visualChanges) with(ctx context.Context) context.Context {
	if c.n == 0 {
		return ctx
	}
	return context.WithValue(ctx, visualChangesKey{}, c)
}

func (c visualChanges) valid(t visualTurn, v visualObservation) bool {
	// At most three groups of three images (first and latest confirmed
	// events + current). A gapped prefix always requires explicit anchoring.
	// No transient image is visible outside its original revision chain
	// unless that chain was explicitly acknowledged by the screen owner.
	if t.Changes > maxVisualChanges || c.n > t.Changes || (t.Changes > 0 && (t.Depth > maxVisualHistory || (t.Depth > 1 && !t.Anchor) || len(t.history) > int(t.Depth))) {
		return false
	}
	var prior uint64
	if t.Changes > 0 && len(t.history) > 0 {
		for _, entry := range t.history {
			if entry.observation.id <= prior || entry.observation.id >= v.id || entry.changes.n > t.Changes {
				return false
			}
			if entry.changes.n > 0 && entry.changes.views[0].id <= prior {
				return false
			}
			prior = entry.observation.id
		}
	}
	for _, item := range c.views[:c.n] {
		if item.id <= prior || item.id >= v.id || len(item.jpeg) == 0 {
			return false
		}
		prior = item.id
	}
	return true
}

func (c visualChanges) frames() []uint64 {
	held := make([]uint64, 0, c.n)
	for _, item := range c.views[:c.n] {
		held = append(held, item.id)
	}
	return held
}
