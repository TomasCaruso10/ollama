package mlxrunner

import (
	"bytes"
	"encoding/json"
	"image"
	"image/jpeg"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/ollama/ollama/mlx"
	"github.com/ollama/ollama/mlx/mlxtest"
	"github.com/ollama/ollama/mlxrunner/batch"
	"github.com/ollama/ollama/mlxrunner/cache"
	"github.com/ollama/ollama/mlxrunner/model"
)

// A one-image model with no prefix cache, so image feature reuse and
// continuation can be checked independently of score-cache behavior.
type stepVisionModel struct{ previewModel }

func (*stepVisionModel) PrepareMedia(segments []model.Segment) (*model.PreparedRequest, error) {
	return &model.PreparedRequest{
		Tokens: []int32{1},
		Items:  []model.PreparedItem{{Source: 1, Range: [2]int{0, 1}, MediaData: []float32{1}, Dims: []int{1}}},
	}, nil
}
func (*stepVisionModel) NewCaches() []cache.Cache { return nil }
func (*stepVisionModel) Forward(b *batch.Batch, _ []cache.Layer) (*mlx.Array, *mlx.Array) {
	return b.InputIDs.AsType(mlx.DTypeFloat32).ExpandDims(-1), nil
}
func (*stepVisionModel) Unembed(hidden *mlx.Array) *mlx.Array {
	logits := make([]float32, 8)
	if hidden.Floats()[0] == 1 {
		logits[2] = 1
	} else {
		logits[7] = 1
	}
	return mlx.FromValues(logits, 1, 1, 8)
}

func TestVisualNextLifecycle(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		calls := 0
		m := &stepVisionModel{}
		m.calls = &calls
		r := &Runner{Model: m, Tokenizer: newTestTokenizer(t, []int32{7}), contextLength: 16, parallel: 1, visual: newVisualCache(4096), Requests: make(chan queuedRequest, 1)}
		defer r.visual.close()
		s := &batchScheduler{r: r, slots: make([]*batchSlot, 1)}
		var jpegData bytes.Buffer
		if err := jpeg.Encode(&jpegData, image.NewGray(image.Rect(0, 0, 4, 4)), nil); err != nil {
			t.Fatal(err)
		}
		h := r.visualNext()
		send := func(prepare bool, previous []int32) map[string]any {
			raw, err := json.Marshal(map[string]any{
				"Prompt": "[img-0]", "prepare_only": prepare, "previous": previous,
				"Media": []any{map[string]any{"id": 0, "Kind": "image", "data": jpegData.Bytes(), "tag_offsets": []int{0}}},
			})
			if err != nil {
				t.Fatal(err)
			}
			w := httptest.NewRecorder()
			done := make(chan struct{})
			go func() {
				defer close(done)
				h(w, httptest.NewRequest("POST", "/v1/vision/next", bytes.NewReader(raw)))
			}()
			select {
			case job := <-r.Requests:
				s.admit(job)
				s.step()
			case <-done:
				t.Fatalf("didn't schedule: %d %s", w.Code, w.Body.String())
			case <-time.After(3 * time.Second):
				t.Fatal("no request admitted")
			}
			select {
			case <-done:
			case <-time.After(3 * time.Second):
				t.Fatal("no response after evaluation")
			}
			var out map[string]any
			if w.Code != 200 || json.Unmarshal(w.Body.Bytes(), &out) != nil {
				t.Fatalf("%d %s", w.Code, w.Body.String())
			}
			return out
		}
		prepare := send(true, nil)
		if prepare["encoded"] != float64(1) || prepare["token"] != nil || prepare["message"] != nil {
			t.Fatalf("early output: %v", prepare)
		}
		first := send(false, nil)
		if first["hits"] != float64(1) || first["eos"] != false || first["text"] != "2" {
			t.Fatalf("unexpected first token: %v", first)
		}
		last := send(false, []int32{2})
		if last["hits"] != float64(1) || last["tokens"] != float64(2) || last["eos"] != true || last["message"] != "2" || calls != 1 {
			t.Fatalf("unexpected EOS: %v calls=%d", last, calls)
		}
	})
}
