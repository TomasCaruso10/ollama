package mlxrunner

import "bytes"

// visualHold belongs to one visual session and one immutable request.
// Nothing from the decoder (including a partial token or an error body)
// can leave the session until a byte-identical command has been committed.
// Only one candidate may exist. A different observed JPEG withdraws it,
// even if a later observation happens to match the original again.
type visualHold struct {
	id, frame uint64
	sha       string
	payload   []byte
	records   []visualUpdate
	bytes     int
	done      bool
}

func newVisualHold(cmd visualCommand) *visualHold {
	return &visualHold{id: cmd.ID, frame: cmd.Frame, sha: cmd.pinned.sha, payload: cmd.Payload}
}

func (h *visualHold) matches(cmd visualCommand, latest visualObservation) bool {
	return h != nil && cmd.ID == h.id && cmd.Frame == latest.id && latest.id > h.frame &&
		latest.sha == h.sha && bytes.Equal(cmd.Payload, h.payload)
}

func (h *visualHold) collect(ev visualUpdate, send func(visualUpdate) bool) bool {
	if h.done || ev.ID != h.id || ev.Frame != h.frame || h.bytes+len(ev.Body) > 1<<20 || len(h.records) >= 128 {
		return false
	}
	h.bytes += len(ev.Body)
	h.records = append(h.records, ev)
	h.done = ev.Event != "step"
	switch {
	case h.done:
		return send(visualUpdate{Event: "staged", ID: h.id, Frame: h.frame})
	case len(h.records) == 1:
		return send(visualUpdate{Event: "working", ID: h.id, Frame: h.frame})
	default:
		return true
	}
}

func (h *visualHold) publish(latest visualObservation, send func(visualUpdate) bool) bool {
	if !send(visualUpdate{Event: "committed", ID: h.id, Frame: latest.id, SHA: latest.sha}) {
		return false
	}
	for _, record := range h.records {
		if !send(record) {
			return false
		}
	}
	return true
}
