package mlxrunner

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
)

// Frame receipts and request commits are deliberately independent. A
// replacement pins one immutable observation; a later one never edits
// the bytes or text of a running decoder. The next command can supersede
// its predecessor before that predecessor has finished.
const sessionFrameWindow = 8
const sessionFrameMax = 1 << 20

type visualObservation struct {
	id   uint64
	sha  string
	jpeg []byte
}

type visualFrames struct {
	last  uint64
	views [sessionFrameWindow]visualObservation
}

func (f *visualFrames) get(id uint64) (visualObservation, bool) {
	v := f.views[id%sessionFrameWindow]
	return v, id != 0 && v.id == id
}

// JPEG bytes can be omitted only for an exact repeat of the immediately
// preceding view. Never resolve a missing or evicted ID to "latest".
func (f *visualFrames) observe(id uint64, payload []byte) (visualObservation, bool) {
	var in struct {
		SHA  string `json:"sha256"`
		JPEG []byte `json:"jpeg"`
	}
	var empty visualObservation
	if id <= f.last || len(payload) > 2<<20 {
		return empty, false
	}
	dec := json.NewDecoder(bytes.NewReader(payload))
	dec.DisallowUnknownFields()
	if dec.Decode(&in) != nil || dec.Decode(new(any)) != io.EOF || len(in.SHA) != 64 {
		return empty, false
	}
	if len(in.JPEG) == 0 {
		v, ok := f.get(f.last)
		if !ok || v.sha != in.SHA {
			return empty, false
		}
		in.JPEG = v.jpeg
	} else {
		if len(in.JPEG) > sessionFrameMax || previewPixels(in.JPEG) == 0 {
			return empty, false
		}
		digest := sha256.Sum256(in.JPEG)
		if hex.EncodeToString(digest[:]) != in.SHA {
			return empty, false
		}
	}
	v := visualObservation{id, in.SHA, in.JPEG}
	f.last, f.views[id%sessionFrameWindow] = id, v
	return v, true
}

type visualFrameKey struct{}

func withVisualFrame(ctx context.Context, v visualObservation) context.Context {
	if v.id == 0 {
		return ctx
	}
	return context.WithValue(ctx, visualFrameKey{}, v)
}
