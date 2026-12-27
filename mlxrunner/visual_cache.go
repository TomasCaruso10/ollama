package mlxrunner

import (
	"crypto/sha256"
	"encoding/binary"
	"log/slog"
	"os"
	"strconv"
	"time"

	"github.com/ollama/ollama/mlx"
	"github.com/ollama/ollama/mlxrunner/model"
)

// Only opt in for a single image per segment, with features determined by
// its original bytes and dimensions alone (not its prompt or position).
type reusableVision interface {
	model.MediaModel
	ReusableImageFeatures()
}

// Same length-delimited identity as upstream's persistentMediaDigest.
// A short prefix-trie fold isn't sufficient for independent lookups.
func imageDigest(data []byte, dims []int) [32]byte {
	h := sha256.New()
	var b [8]byte
	binary.LittleEndian.PutUint64(b[:], uint64(len(data)))
	h.Write(b[:])
	h.Write(data)
	for _, d := range dims {
		binary.LittleEndian.PutUint64(b[:], uint64(d))
		h.Write(b[:])
	}
	var digest [32]byte
	copy(digest[:], h.Sum(nil))
	return digest
}

type visualEntry struct {
	key     [32]byte
	feature *mlx.Array
	bytes   int
}

// Single MLX worker, owned by one model load. Oldest entry first. Each
// request owns a separate handle, so eviction never invalidates a batch.
type visualCache struct {
	scope       *mlx.Scope
	entries     []visualEntry
	limit, used int
}

func newVisualCache(limit int) *visualCache {
	if limit <= 0 {
		return nil
	}
	return &visualCache{scope: mlx.NewScope(), limit: limit}
}

func (r *Runner) configureVision() {
	if _, ok := r.Model.(reusableVision); !ok {
		return
	}
	n, err := strconv.Atoi(os.Getenv("OLLAMA_MLX_VISION_CACHE_BYTES"))
	if err == nil && n > 0 {
		r.visual = newVisualCache(n)
		slog.Info("MLX visual cache enabled", "bytes", n)
	}
	r.profileVision = os.Getenv("OLLAMA_MLX_VISION_PROFILE") == "1"
}

func (c *visualCache) get(key [32]byte) *mlx.Array {
	if c == nil || key == ([32]byte{}) {
		return nil
	}
	for i, e := range c.entries {
		if e.key == key {
			copy(c.entries[i:], c.entries[i+1:])
			c.entries[len(c.entries)-1] = e
			return e.feature.Clone()
		}
	}
	return nil
}

func (c *visualCache) put(key [32]byte, a *mlx.Array) {
	if c == nil || key == ([32]byte{}) {
		return
	}
	n := a.NumBytes()
	if n <= 0 || n > c.limit {
		return
	}
	for len(c.entries) >= 32 || c.used > c.limit-n {
		e := c.entries[0]
		c.scope.Discard(e.feature)
		c.used -= e.bytes
		c.entries = c.entries[1:]
	}
	held := a.Clone()
	c.scope.Attach(held)
	c.entries = append(c.entries, visualEntry{key, held, n})
	c.used += n
}

func (c *visualCache) close() {
	if c != nil {
		c.scope.Close()
		c.entries = nil
		c.used = 0
	}
}

func (m *requestMedia) feature(item mediaItem) *mlx.Array {
	if a := m.cache.get(item.digest); a != nil {
		m.hits++
		return a
	}
	var start time.Time
	if m.profile || m.cache != nil {
		m.encoded++
		start = time.Now()
	}
	a := mlx.ScopedArrays(func() []*mlx.Array {
		data := mlx.FromValues(item.item.MediaData, item.item.Dims...)
		return []*mlx.Array{m.model.EncodeMedia(item.item, data)}
	})[0]
	if !start.IsZero() {
		m.graph += time.Since(start)
	}
	// Normal mode keeps the original lazy graph. Profiling deliberately
	// inserts a barrier: elapsed time also includes pending stream work.
	if m.profile {
		start = time.Now()
		mlx.Eval(a)
		m.wait += time.Since(start)
	}
	m.cache.put(item.digest, a)
	return a
}

func (m *requestMedia) report(req *batchRequest, err error) {
	if m == nil || (m.cache == nil && !m.profile) {
		return
	}
	used := 0
	if m.cache != nil {
		used = m.cache.used
	}
	slog.Info("MLX visual step", "items", len(m.items), "hits", m.hits, "encoded", m.encoded,
		"cache_bytes", used, "profile", m.profile, "prepare_us", req.request.prepareTime.Microseconds(),
		"queue_us", req.queueTime.Microseconds(), "graph_us", m.graph.Microseconds(), "vision_wait_us", m.wait.Microseconds(),
		"state_eval_us", m.stateEval.Microseconds(), "prefill_us", req.promptEval.Microseconds(),
		"elapsed_us", time.Since(req.admittedAt).Microseconds(), "failed", err != nil)
}
