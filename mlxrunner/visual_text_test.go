package mlxrunner

import (
	"bytes"
	"encoding/json"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/ollama/ollama/mlx/mlxtest"
	"github.com/ollama/ollama/mlxrunner/model"
)

type stageVisionModel struct{ stepVisionModel }

func (m *stageVisionModel) PrepareMedia(segments []model.Segment) (*model.PreparedRequest, error) {
	if len(segments) == 1 && segments[0].Data == nil {
		return &model.PreparedRequest{Tokens: segments[0].Tokens}, nil
	}
	return m.stepVisionModel.PrepareMedia(segments)
}

func TestVisualPrefixCannotSample(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		m := &stageVisionModel{}
		r := &Runner{Model: m, Tokenizer: newTestTokenizer(t, []int32{7}), contextLength: 16, parallel: 1, visual: newVisualCache(4096), Requests: make(chan queuedRequest, 1)}
		defer r.visual.close()
		handler := r.visualNext()
		for _, bad := range []string{
			`{"Prompt":"123"}`,
			`{"Prompt":"123","text_prefix":true}`,
			`{"Prompt":"123","prepare_only":true}`,
			`{"Prompt":"123","prepare_only":true,"text_prefix":true,"stream_steps":1}`,
			`{"Prompt":"123","prepare_only":true,"text_prefix":true,"previous":[1]}`,
		} {
			w := httptest.NewRecorder()
			handler(w, httptest.NewRequest("POST", "/v1/vision/next", bytes.NewBufferString(bad)))
			if w.Code != 400 {
				t.Fatalf("accepted %s", bad)
			}
		}
		scheduler := &batchScheduler{r: r, slots: make([]*batchSlot, 1)}
		w := httptest.NewRecorder()
		done := make(chan struct{})
		go func() {
			defer close(done)
			handler(w, httptest.NewRequest("POST", "/v1/vision/next", bytes.NewBufferString(`{"Prompt":"123","text_prefix":true,"prepare_only":true}`)))
		}()
		select {
		case req := <-r.Requests:
			scheduler.admit(req)
			scheduler.step()
		case <-done:
			t.Fatalf("no admission: %s", w.Body.String())
		case <-time.After(4 * time.Second):
			t.Fatal("no evaluation")
		}
		select {
		case <-done:
		case <-time.After(4 * time.Second):
			t.Fatal("no completion")
		}
		var answer map[string]any
		if w.Code != 200 || json.Unmarshal(w.Body.Bytes(), &answer) != nil || answer["text_prefix"] != true || answer["token"] != nil || answer["message"] != nil || answer["tokens"] == nil {
			t.Fatalf("unexpected output: %d %s", w.Code, w.Body.String())
		}
	})
}
