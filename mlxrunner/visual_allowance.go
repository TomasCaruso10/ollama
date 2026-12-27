package mlxrunner

import (
	"errors"

	"github.com/ollama/ollama/mlxrunner/tokenizer"
)

// visualAllowance is an optional decode-time boundary for the Inkling2
// non-public frame, not a limit on the action string. It can only narrow a
// mask that already allows the model's own closing token. Never sample an
// invalid close (e.g. within a truncated UTF-8 character).
// Values are copied when scoring speculative continuations. Only the
// committed stream mutates the live counter. No text or token list retained.
type visualAllowanceKey struct{}
type visualAllowance struct {
	start, answer, close      int32
	limit, used               int
	active, finished, atLimit bool
}

func (t visualTurn) validAllowance() bool {
	return t.Allowance == 0 || ((t.Effort == "low" || t.Effort == "minimal") && t.Allowance >= 8 && t.Allowance <= t.Budget-48 && t.Allowance <= 464)
}

func (g *grammar) attachAllowance(tok *tokenizer.Tokenizer, limit int) error {
	if g == nil || tok == nil || g.allowance != nil || limit < 8 || limit > 464 {
		return errors.New("visual allowance requires an isolated grammar and tokenizer")
	}
	special := func(marker string) int32 {
		id := tok.Encode(marker, false)
		if len(id) != 1 || id[0] < 0 || int(id[0]) >= tok.VocabSize() || tok.IsEOS(id[0]) || tok.Decode(id) != marker {
			return -1
		}
		return id[0]
	}
	a := visualAllowance{start: special("<|content_thinking|>"), answer: special("<|content_text|>"), close: special("<|end_message|>"), limit: limit}
	if a.start < 0 || a.answer < 0 || a.close < 0 || a.start == a.answer || a.start == a.close || a.answer == a.close {
		return errors.New("unsupported visual frame markers")
	}
	g.allowance = &a
	return nil
}

func (a *visualAllowance) commit(id int32) {
	if a == nil || a.finished || a.limit == 0 {
		return
	}
	if !a.active {
		if id == a.answer {
			a.finished = true
		}
		if id == a.start {
			a.active = true
		}
		return
	}
	if id == a.close {
		a.atLimit = a.used >= a.limit
		a.active = false
		a.finished = true
	} else {
		a.used++
	}
}

func (a visualAllowance) restrict(mask []int32) bool {
	if !a.active || a.finished || a.limit == 0 || a.used < a.limit || a.close < 0 || int(a.close)/32 >= len(mask) {
		return false
	}
	word := a.close / 32
	bit := int32(1) << uint(a.close%32)
	if mask[word]&bit == 0 {
		return false
	}
	clear(mask)
	mask[word] = bit
	return true
}
