package mlxrunner

import "encoding/json"

// visualRewind is owned by a single experimental stream, not by the model or
// the prefix cache. Retain one predecessor of an unconfirmed public output.
// It is the last window used for the corresponding proposal, never a copy
// of a decoder, tentative tokens or prior stacks of snapshots.
//
// The client acknowledges a result implicitly by extending it on its next
// request. Until a new request is admitted, a late cancel may still arrive
// from the desktop owner checking the current screen. There is no undo of
// physical input. A command received after a new admission cannot roll back
// that admission.
type visualRewind struct {
	id    uint64
	prior visualJournal
}

type visualRewindKey struct{}

func (u *visualRewind) remember(j visualJournal, cmd visualCommand, ev visualUpdate) {
	*u = visualRewind{}
	if ev.Event != "result" || ev.ID == 0 || ev.ID != cmd.ID || cmd.Frame != ev.Frame || cmd.pinned.id != cmd.Frame ||
		(cmd.Op != "next" && cmd.Op != "revise") || len(j.rows) == 0 || len(cmd.Payload) > 256<<10 {
		return
	}
	var turn visualTurn
	if json.Unmarshal(cmd.Payload, &turn) != nil || !cmd.acceptsKind(turn.Kind) || turn.Depth == 0 || turn.After == 0 {
		return
	}
	prior, ok := j.recall(turn, cmd.pinned)
	if !ok || len(prior) == 0 || prior[len(prior)-1].id >= ev.ID {
		return
	}
	// Even a length-limited response can race cancellation. It must not
	// poison prior observations, nor create a right to extend the failed
	// response itself. Only the retired request can restore this window.
	*u = visualRewind{id: cmd.ID, prior: j}
}

func (u *visualRewind) cancel(j *visualJournal, id uint64) {
	if id != 0 && id == u.id {
		*j = u.prior
		*u = visualRewind{}
		return
	}
	// An older cancellation cannot bring back a revoked ancestor even
	// if the last append evicted it from the active window.
	for _, row := range u.prior.rows {
		if row.id == id {
			*u = visualRewind{}
			*j = visualJournal{}
			return
		}
	}
	j.revoke(id)
}
