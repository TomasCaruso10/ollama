package mlxrunner

import (
	"context"
	"encoding/json"
)

// visualRevision is private to one connection and owned by its event loop.
// An ID refers to exactly one immutable prompt. The client may replace the
// pixels but cannot submit a completion or change the prompt via "revise".
type visualRevision struct {
	native bool
	job    visualCommand
	ids    []int32
	ready  bool
}

type visualDraftKey struct{}

func (d *visualRevision) begin(cmd visualCommand) {
	*d = visualRevision{}
	if cmd.Frame == 0 || len(cmd.Payload) > 256<<10 {
		return
	}
	var p struct {
		Kind     string  `json:"kind"`
		Changes  uint8   `json:"changes"`
		Steps    int     `json:"stream_steps"`
		Previous []int32 `json:"previous"`
		Verify   bool    `json:"verify_previous"`
		Prepare  bool    `json:"prepare_only"`
	}
	if json.Unmarshal(cmd.Payload, &p) != nil || p.Prepare || p.Verify || len(p.Previous) != 0 {
		return
	}
	d.native = cmd.acceptsKind(p.Kind) && p.Steps == 0
	if !d.native && (p.Steps < 1 || p.Steps > 128) {
		return
	}
	d.job = cmd
	if d.native && p.Changes > 0 {
		var ok bool
		d.job.changes, ok = cmd.changes.appendView(cmd.pinned, p.Changes)
		if !ok || cmd.pinned.id != cmd.Frame {
			*d = visualRevision{}
			return
		}
	}
	d.job.pinned = visualObservation{}
	d.ready = true
}

func (d *visualRevision) record(ev visualUpdate) {
	if !d.ready || d.native || d.job.ID != ev.ID || len(d.ids) >= visualMaxProvisional {
		return
	}
	var step struct {
		Token       *int32
		Agreed      int
		Provisional int
	}
	if json.Unmarshal(ev.Body, &step) != nil || step.Token == nil || *step.Token < 0 {
		d.ready = false
		return
	}
	if len(d.ids) == 0 {
		if step.Provisional != len(d.job.draft) || step.Agreed < 0 || step.Agreed > len(d.job.draft) {
			d.ready = false
			return
		}
		d.ids = append(d.ids, d.job.draft[:step.Agreed]...)
	}
	if len(d.ids) < visualMaxProvisional {
		d.ids = append(d.ids, *step.Token)
	}
}

func (d *visualRevision) inherit(cmd *visualCommand) bool {
	if !d.ready || d.job.ID != cmd.Parent || cmd.Frame <= d.job.Frame {
		return false
	}
	cmd.Payload = d.job.Payload
	cmd.changes = d.job.changes
	cmd.draft = append([]int32(nil), d.ids...)
	return true
}

func withVisualDraft(ctx context.Context, ids []int32) context.Context {
	if len(ids) == 0 {
		return ctx
	}
	return context.WithValue(ctx, visualDraftKey{}, ids)
}
