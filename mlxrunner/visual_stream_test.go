package mlxrunner

import (
	"bytes"
	"encoding/json"
	"github.com/ollama/ollama/mlx/mlxtest"
	"github.com/ollama/ollama/mlxrunner/model"
	"image"
	"image/jpeg"
	"net/http/httptest"
	"testing"
	"time"
)

func TestVisualStreamBounds(t *testing.T) {
	if !validVisualStream(128, 1, false, []string{"\n"}) || !validVisualStream(0, 0, true, nil) {
		t.Fatal("valid requests rejected")
	}
	if validVisualStream(129, 0, false, nil) || validVisualStream(128, 2, false, nil) || validVisualStream(2, 0, true, nil) || validVisualStream(2, 0, false, []string{""}) || validVisualStream(0, 0, false, []string{"x"}) {
		t.Fatal("invalid request")
	}
	if visualStepEnd(false, "DONE", []string{"\n"}, true) != "length" || visualStepEnd(false, "A\n", []string{"\n"}, true) != "stop" || visualStepEnd(true, "", nil, true) != "eos" {
		t.Fatal("incorrect stop")
	}
	a := []mediaItem{{item: &model.PreparedItem{MediaData: []float32{1}}}}
	b := visualStepItems(a)
	b[0].item.MediaData = nil
	if a[0].item.MediaData == nil {
		t.Fatal("lost original pixels")
	}
}

func TestVisualStreamHTTP(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		calls := 0
		m := &stepVisionModel{}
		m.calls = &calls
		r := &Runner{Model: m, Tokenizer: newTestTokenizer(t, []int32{7}), contextLength: 16, parallel: 1, visual: newVisualCache(4096), Requests: make(chan queuedRequest, 1)}
		defer r.visual.close()
		scheduler := &batchScheduler{r: r, slots: make([]*batchSlot, 1)}
		var b bytes.Buffer
		if err := jpeg.Encode(&b, image.NewGray(image.Rect(0, 0, 4, 4)), nil); err != nil {
			t.Fatal(err)
		}
		for _, tc := range []struct {
			limit int
			stops []string
			want  string
			n     int
		}{{4, nil, "eos", 2}, {1, nil, "length", 1}, {3, []string{"2"}, "stop", 1}} {
			body, err := json.Marshal(map[string]any{"Prompt": "[img-0]", "Media": []any{map[string]any{"id": 0, "Kind": "image", "data": b.Bytes(), "tag_offsets": []int{0}}}, "stream_steps": tc.limit, "stop": tc.stops})
			if err != nil {
				t.Fatal(err)
			}
			w := httptest.NewRecorder()
			done := make(chan struct{})
			go func() {
				defer close(done)
				r.visualNext()(w, httptest.NewRequest("POST", "/v1/vision/next", bytes.NewReader(body)))
			}()
			for range tc.n {
				select {
				case job := <-r.Requests:
					scheduler.admit(job)
					scheduler.step()
				case <-done:
					t.Fatal("missing token")
				case <-time.After(time.Second * 4):
					t.Fatal("timeout")
				}
			}
			select {
			case <-done:
			case <-time.After(time.Second * 4):
				t.Fatal("missing close")
			}
			if w.Code != 200 || !w.Flushed || w.Header().Get("Content-Type") != "application/x-ndjson" {
				t.Fatalf("unexpected stream %v", w)
			}
			dec := json.NewDecoder(w.Body)
			for i := range tc.n {
				var msg struct {
					Step            int
					Message, Finish string
				}
				if err := dec.Decode(&msg); err != nil || msg.Step != i || msg.Message != "2" || i == tc.n-1 && msg.Finish != tc.want || i != tc.n-1 && msg.Finish != "" {
					t.Fatalf("unexpected token %+v err=%v", msg, err)
				}
			}
			if dec.More() {
				t.Fatal("extra tokens")
			}
		}
		if calls != 1 {
			t.Fatalf("encoded %d times", calls)
		}
	})
}
