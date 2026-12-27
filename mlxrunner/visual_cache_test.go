package mlxrunner

import (
	"testing"

	"github.com/ollama/ollama/mlx"
	"github.com/ollama/ollama/mlx/mlxtest"
	"github.com/ollama/ollama/mlxrunner/model"
)

func TestVisualIdentity(t *testing.T) {
	a := imageDigest([]byte("a"), []int{1, 2})
	if a == imageDigest([]byte("b"), []int{1, 2}) || a == imageDigest([]byte("a"), []int{2, 1}) || a == imageDigest([]byte("a"), []int{1, 2, 0}) {
		t.Fatal("ambiguous identity")
	}
	if newVisualCache(0) != nil || newVisualCache(-1) != nil {
		t.Fatal("disabled cache allocated")
	}
}

func TestVisualSlidingWindow(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		calls := 0
		r := &Runner{Model: encodeCountingModel{calls: &calls}, visual: newVisualCache(3 * 64)}
		defer r.visual.close()
		window := func(ids string) *requestMedia {
			var items []mediaItem
			for n, id := range []byte(ids) {
				pos := n * 4
				p := &model.PreparedItem{Range: [2]int{pos, pos + 4}, Dims: []int{1}, MediaData: []float32{float32(id)}}
				items = append(items, mediaItem{pos: pos, length: 4, item: p, digest: imageDigest([]byte{id}, p.Dims)})
			}
			m := r.openMedia(request{MediaItems: items})
			m.batchMedia(0, len(ids)*4)
			return m
		}
		a := window("ABC")
		defer a.close()
		b := window("BCD")
		defer b.close()
		if calls != 4 || b.hits != 2 || b.encoded != 1 || r.visual.used != 192 {
			t.Fatalf("calls=%d hits=%d bytes=%d", calls, b.hits, r.visual.used)
		}
		c := window("DCB")
		defer c.close()
		if c.hits != 3 || c.manifest[2].Pos != 8 {
			t.Fatal("reordered features not reused in new positions")
		}
		d := window("A")
		defer d.close()
		if calls != 5 {
			t.Fatal("eviction failed")
		}
		r.visual.close()
		mlx.Eval(a.features...)
		mlx.Eval(b.features...)
		a.free(12)
		if a.features[0] != nil || b.features[0].NumBytes() != 64 {
			t.Fatal("request handle lifetime")
		}
	})
}

func TestVisualLimits(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		cache := newVisualCache(1024)
		defer cache.close()
		cache.put([32]byte{}, mlx.Zeros(mlx.DTypeFloat32, 1))
		cache.put([32]byte{1}, mlx.Zeros(mlx.DTypeFloat32, 257))
		if cache.used != 0 {
			t.Fatal("uncacheable entry retained")
		}
		for i := byte(1); i <= 33; i++ {
			cache.put([32]byte{i}, mlx.Zeros(mlx.DTypeFloat32, 1))
		}
		if len(cache.entries) != 32 || cache.used != 128 || cache.get([32]byte{1}) != nil {
			t.Fatal("entry bound")
		}
	})
}
