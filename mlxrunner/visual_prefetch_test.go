package mlxrunner

import (
	"bytes"
	"encoding/json"
	"image"
	"image/jpeg"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/ollama/ollama/mlx"
	"github.com/ollama/ollama/mlx/mlxtest"
	"github.com/ollama/ollama/mlxrunner/model"
)

type previewModel struct{ encodeCountingModel }

func (previewModel) ReusableImageFeatures() {}
func (previewModel) PrepareMedia(_ []model.Segment) (*model.PreparedRequest, error) {
	return &model.PreparedRequest{Tokens: []int32{1, 1}, Items: []model.PreparedItem{{Source: 0, Range: [2]int{0, 2}, MediaData: []float32{1}, Dims: []int{1}}}}, nil
}
func TestVisualPrefetch(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		calls := 0
		r := &Runner{Model: previewModel{encodeCountingModel{calls: &calls}}, visual: newVisualCache(1024)}
		defer r.visual.close()
		h := r.visualHandler()
		send := func(data []byte) *httptest.ResponseRecorder {
			w := httptest.NewRecorder()
			h(w, httptest.NewRequest("POST", "/v1/vision/prefetch", bytes.NewReader(data)))
			return w
		}
		if w := send([]byte("not a JPEG")); w.Code != http.StatusBadRequest || calls != 0 {
			t.Fatal("invalid JPEG evaluated")
		}
		var b bytes.Buffer
		if err := jpeg.Encode(&b, image.NewGray(image.Rect(0, 0, 12, 12)), nil); err != nil {
			t.Fatal(err)
		}
		for i := 0; i < 2; i++ {
			w := send(b.Bytes())
			var result struct{ Hit, Cached bool }
			if w.Code != 200 || json.Unmarshal(w.Body.Bytes(), &result) != nil || !result.Cached || result.Hit != (i == 1) || calls != 1 {
				t.Fatalf("iteration %d %s calls=%d", i, w.Body.String(), calls)
			}
		}
	})
}

func TestVisualNextValidation(t *testing.T) {
	r := &Runner{}
	h := r.visualNext()
	for _, raw := range []string{"{}", `{"media":[{}]}`, `{"media":[{"Kind":"image","data":"YQ=="}]}`, `{"Prompt":"x","Candidates":["a"]}`} {
		w := httptest.NewRecorder()
		h(w, httptest.NewRequest("POST", "/v1/vision/next", bytes.NewBufferString(raw)))
		if w.Code != 400 {
			t.Errorf("status=%d", w.Code)
		}
	}
}

func TestVisualFullVocabulary(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		a := mlx.FromValues([]float32{-1.5, 2, 0, 1, 3.5}, 1, 1, 5)
		if id := greedyVisualToken(a); id != 4 {
			t.Fatalf("token=%d", id)
		}
	})
}

func TestVisualContinuationIDs(t *testing.T) {
	stop := func(id int32) bool { return id == 2 }
	for _, ids := range [][]int32{nil, {0, 1, 3}, {3, 3, 1}} {
		if !validVisualContinuation(ids, 4, stop) {
			t.Errorf("valid prefix %v rejected", ids)
		}
	}
	for _, ids := range [][]int32{{-1}, {4}, {0, 2}, {2, 1}} {
		if validVisualContinuation(ids, 4, stop) {
			t.Errorf("invalid prefix %v accepted", ids)
		}
	}
}

func TestVisualContinuationFraming(t *testing.T) {
	h := (&Runner{}).visualNext()
	for _, raw := range []string{
		`{"Prompt":"a","media":[{}]}{}`,
		`{"Prompt":"a","media":[{}],"prepare_only":true,"previous":[1]}`,
		`{"Prompt":"a","media":[{}],"previous":[0.5]}`,
	} {
		w := httptest.NewRecorder()
		h(w, httptest.NewRequest("POST", "/v1/vision/next", bytes.NewBufferString(raw)))
		if w.Code != 400 || w.Body.String() != "expected a visual prompt\n" {
			t.Errorf("bad frame: %d %s", w.Code, w.Body.String())
		}
	}
}
