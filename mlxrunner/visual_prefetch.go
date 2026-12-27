package mlxrunner

import (
	"bytes"
	"encoding/json"
	"errors"
	"image/jpeg"
	"io"
	"net/http"
	"time"

	"github.com/ollama/ollama/mlx"
	"github.com/ollama/ollama/mlxrunner/model"
)

// A single admission per runner: preview traffic must not create an
// unbounded second queue next to the generation scheduler. This is only
// installed on the loopback runner when the visual cache is enabled.
func (r *Runner) visualHandler() http.HandlerFunc {
	gate := make(chan struct{}, 1)
	return func(w http.ResponseWriter, req *http.Request) {
		select {
		case gate <- struct{}{}:
			defer func() { <-gate }()
		default:
			http.Error(w, "vision busy", http.StatusTooManyRequests)
			return
		}
		start := time.Now()
		data, err := io.ReadAll(http.MaxBytesReader(w, req.Body, 4<<20))
		if err != nil {
			http.Error(w, "cannot read image", http.StatusBadRequest)
			return
		}
		if previewPixels(data) == 0 {
			http.Error(w, "expected JPEG up to 2048x2048", http.StatusBadRequest)
			return
		}
		mm := r.Model.(reusableVision)
		segments := []model.Segment{{Kind: "image", Data: data}}
		prepared, err := mm.PrepareMedia(segments)
		if err != nil {
			http.Error(w, "image rejected", http.StatusBadRequest)
			return
		}
		items, err := bindItems(prepared, segments)
		if err != nil || len(items) != 1 {
			http.Error(w, "expected one image", http.StatusBadRequest)
			return
		}
		item := items[0]
		item.digest = imageDigest(data, item.item.Dims)
		ready := time.Now()
		var admitted time.Time
		var hit, stored bool
		err = r.onMLX(req.Context(), func() error {
			if err := req.Context().Err(); err != nil {
				return err
			}
			admitted = time.Now()
			mlx.Scoped(func() {
				m := requestMedia{model: mm, cache: r.visual}
				feature := m.feature(item)
				hit = m.hits == 1
				// The response reports a completed eval, not a submitted lazy graph.
				mlx.Eval(feature)
				stored = r.visual.get(item.digest) != nil
			})
			return nil
		})
		if err != nil {
			if !errors.Is(err, req.Context().Err()) {
				http.Error(w, "worker unavailable", http.StatusServiceUnavailable)
			}
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"cached": stored, "hit": hit,
			"prepare_us": ready.Sub(start).Microseconds(), "queue_us": admitted.Sub(ready).Microseconds(),
			"worker_us": time.Since(admitted).Microseconds()})
	}
}

func previewPixels(data []byte) int {
	info, err := jpeg.DecodeConfig(bytes.NewReader(data))
	if err != nil || info.Width <= 0 || info.Height <= 0 || info.Width > 2048 || info.Height > 2048 {
		return 0
	}
	return info.Width * info.Height
}
