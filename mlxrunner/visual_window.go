package mlxrunner

import (
	"context"
	"encoding/json"
	"net/http"
)

// An adapter returning to the stream can have a small public image history
// but no native model history. In this opt-in mode a transaction is one
// contiguous batch of new observations, oldest first. It never imports model
// messages, ids from the camera or KV state, nor borrows a frame from a
// previous transaction. The external owner is responsible for receipts,
// scope and mapping the public image hashes to the local observation ids.
const visualWindowHeader = "X-Ollama-Visual-Window"

type visualWindowKey struct{}

func visualWindowContext(w http.ResponseWriter, r *http.Request, ctx context.Context) context.Context {
	if r.URL.Path == "/v1/vision/converse" && r.Header.Get(visualWindowHeader) == "1" && r.Header.Get("X-Ollama-Visual-Rewind") == "" {
		w.Header().Set(visualWindowHeader, "1")
		return context.WithValue(ctx, visualWindowKey{}, true)
	}
	return ctx
}

type visualWindow struct {
	floor uint64
}

// No timestamp-derived or client-selected frame offsets. Only the local
// observation ring may supply pixels. Check the entire batch before advancing.
func (b *visualWindow) bind(cmd *visualCommand, views *visualFrames) bool {
	if cmd.Op != "next" || cmd.Frame != views.last || cmd.Frame <= b.floor || cmd.Frame-b.floor > maxVisualChanges+1 || len(cmd.Payload) > 256<<10 || cmd.changes.n != 0 {
		return false
	}
	var turn visualTurn
	if json.Unmarshal(cmd.Payload, &turn) != nil || !cmd.acceptsKind(turn.Kind) || turn.Depth != 0 || turn.Anchor || turn.After != 0 || turn.Scope != "" || uint64(turn.Changes)+1 != cmd.Frame-b.floor {
		return false
	}
	if _, ok := views.get(cmd.Frame); !ok {
		return false
	}
	var batch visualChanges
	for n := b.floor + 1; n < cmd.Frame; n++ {
		view, ok := views.get(n)
		if !ok {
			return false
		}
		batch, ok = batch.appendView(view, turn.Changes)
		if !ok {
			return false
		}
	}
	cmd.changes = batch
	b.floor = cmd.Frame
	return true
}
