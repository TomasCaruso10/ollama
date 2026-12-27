package mlxrunner

import (
	"errors"

	"github.com/ollama/ollama/mlx"
)

// Re-evaluate speculative token IDs on a fresh observation. The scores
// are produced by the target model, not a second model or an action parser.
// An upper bound also caps the temporary all-vocabulary projection.
const visualMaxProvisional = 16

func visualAgreement(proposed, fresh []int32) (int, int32, error) {
	if len(proposed) == 0 || len(proposed) > visualMaxProvisional || len(fresh) != len(proposed)+1 {
		return 0, 0, errors.New("invalid provisional comparison")
	}
	for i, id := range proposed {
		if fresh[i] != id {
			return i, fresh[i], nil
		}
	}
	return len(proposed), fresh[len(proposed)], nil
}

// Only the first mismatch is usable: every later prediction was conditioned
// on an already-rejected prefix. A full match earns one new token.
func (r *Runner) rebaseVisual(hidden *mlx.Array, n int, ids []int32) (int, int32, error) {
	begin := n - len(ids) - 1
	if begin < 0 || len(ids) == 0 || len(ids) > visualMaxProvisional {
		return 0, 0, errors.New("invalid provisional prefix")
	}
	tail := hidden.Slice(mlx.Slice(), mlx.Slice(begin, n), mlx.Slice())
	predictions := r.Model.Unembed(tail).Argmax(-1, false).AsType(mlx.DTypeInt32).Ints()
	return visualAgreement(ids, predictions)
}
