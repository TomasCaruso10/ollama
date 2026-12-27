package mlxrunner

import (
	"bytes"
	"encoding/json"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/ollama/ollama/mlx"
	"github.com/ollama/ollama/mlx/mlxtest"
)

func TestVisualAgreement(t *testing.T) {
	for _, tc := range []struct {
		proposed, fresh []int32
		want            int
		next            int32
	}{
		{[]int32{1, 2, 3}, []int32{0, 2, 3, 4}, 0, 0},
		{[]int32{1, 2, 3}, []int32{1, 6, 3, 4}, 1, 6},
		{[]int32{1, 2, 3}, []int32{1, 2, 3, 4}, 3, 4},
		{[]int32{1, 2, 3}, []int32{1, 2, 7, 3}, 2, 7},
	} {
		got, token, err := visualAgreement(tc.proposed, tc.fresh)
		if err != nil || got != tc.want || token != tc.next {
			t.Fatalf("unexpected decision %d %d %v", got, token, err)
		}
	}
	for _, n := range []int{0, 17} {
		if _, _, err := visualAgreement(make([]int32, n), make([]int32, n+1)); err == nil {
			t.Fatal("unbounded comparison")
		}
	}
	if _, _, err := visualAgreement([]int32{3}, []int32{3}); err == nil {
		t.Fatal("missing bonus position")
	}
}

type rebaseModel struct{ stepVisionModel }

func (*rebaseModel) Unembed(hidden *mlx.Array) *mlx.Array {
	var logits []float32
	for _, id := range hidden.Floats() {
		row := make([]float32, 8)
		next := 7
		if id == 1 {
			next = 2
		}
		if id == 2 {
			next = 3
		}
		row[next] = 1
		logits = append(logits, row...)
	}
	return mlx.FromValues(logits, 1, len(logits)/8, 8)
}

func TestVisualRebaseHTTP(t *testing.T) {
	_, _, data := observationData(t, 20)
	parent := t.Context()
	mlxtest.Run(t, func(t *mlxtest.T) {
		calls := 0
		m := &rebaseModel{}
		m.calls = &calls
		r := &Runner{Model: m, Tokenizer: newTestTokenizer(t, []int32{7}), contextLength: 64, parallel: 1, visual: newVisualCache(4096), Requests: make(chan queuedRequest, 1)}
		defer r.visual.close()
		scheduler := &batchScheduler{r: r, slots: make([]*batchSlot, 1)}
		for _, tc := range []struct {
			ids    []int32
			keep   int
			reject bool
		}{
			{nil, 0, true}, {[]int32{7}, 0, true}, {make([]int32, 17), 0, true},
			{[]int32{3, 2}, 0, false}, {[]int32{2, 4}, 1, false}, {[]int32{2, 3}, 2, false},
		} {
			body, err := json.Marshal(map[string]any{"Prompt": "[img-0]", "Media": []any{map[string]any{"id": 0, "Kind": "image", "tag_offsets": []int{0}}}, "previous": tc.ids, "stream_steps": 5, "verify_previous": true})
			if err != nil {
				t.Fatal(err)
			}
			w := httptest.NewRecorder()
			done := make(chan struct{})
			ctx := withVisualFrame(parent, visualObservation{id: 1, jpeg: data})
			go func() {
				defer close(done)
				r.visualNext()(w, httptest.NewRequestWithContext(ctx, "POST", "/v1/vision/next", bytes.NewReader(body)))
			}()
			n := 0
		wait:
			for {
				select {
				case job := <-r.Requests:
					n++
					scheduler.admit(job)
					scheduler.step()
				case <-done:
					break wait
				case <-time.After(5 * time.Second):
					t.Fatal("stalled request")
				}
			}
			if tc.reject {
				if n != 0 || w.Code != 400 {
					t.Fatalf("accepted malformed previous %v", tc.ids)
				}
				continue
			}
			if w.Code != 200 || n != 3-tc.keep {
				t.Fatalf("unexpected token count: %d http=%d %s", n, w.Code, w.Body.String())
			}
			dec := json.NewDecoder(w.Body)
			for i := range n {
				var s struct {
					Step, Agreed, Provisional int
					Finish, Message           string
				}
				if err := dec.Decode(&s); err != nil {
					t.Fatal(err)
				}
				if s.Step != i || i == 0 && (s.Agreed != tc.keep || s.Provisional != len(tc.ids)) || i == n-1 && (s.Finish != "eos" || s.Message != "23") {
					t.Fatalf("bad rebase %+v", s)
				}
			}
			if dec.More() {
				t.Fatal("extra token")
			}
		}
	})
}
