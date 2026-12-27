package mlxrunner

import (
	"slices"
	"testing"

	"github.com/ollama/ollama/mlx/mlxtest"
)

func TestVisualAllowanceBoundaries(t *testing.T) {
	for _, tc := range []struct {
		limit, budget int
		effort        string
		ok            bool
	}{
		{0, 512, "none", true}, {-1, 512, "minimal", false}, {7, 512, "low", false}, {8, 56, "low", true}, {9, 56, "low", false}, {64, 512, "none", false}, {128, 512, "minimal", true}, {464, 512, "low", true}, {465, 512, "low", false},
	} {
		q := visualTurn{Allowance: tc.limit, Budget: tc.budget, Effort: tc.effort}
		if q.validAllowance() != tc.ok {
			t.Fatalf("unexpected boundary %+v", tc)
		}
	}
	var g *grammar
	if g.attachAllowance(nil, 60) == nil {
		t.Fatal("missing tokenizer")
	}
	var no *visualAllowance
	no.commit(0)
}

func TestVisualAllowanceMask(t *testing.T) {
	for _, closeID := range []int32{0, 1, 31, 32, 63, 78} {
		a := visualAllowance{start: 110, answer: 113, close: closeID, limit: 2}
		bits := []int32{-1, -1, -1}
		if a.restrict(bits) {
			t.Fatal("boundary without header")
		}
		for _, id := range []int32{110, 2} {
			a.commit(id)
			if a.restrict(bits) {
				t.Fatal("boundary before limit")
			}
		}
		a.commit(5)
		blocked := []int32{-1, -1, -1}
		blocked[closeID/32] &^= int32(1) << uint(closeID%32)
		initial := slices.Clone(blocked)
		if a.restrict(blocked) || !slices.Equal(blocked, initial) {
			t.Fatal("widening a grammar is forbidden")
		}
		a.commit(4)
		if !a.restrict(bits) {
			t.Fatal("missing close")
		}
		for n := range 96 {
			if (bits[n/32]&(1<<uint(n%32)) != 0) != (int32(n) == closeID) {
				t.Fatal("bad packed mask")
			}
		}
		a.commit(closeID)
		a.commit(110)
		if !a.atLimit || !a.finished || a.restrict(bits) {
			t.Fatal("visible text constrained")
		}
	}
}

func TestVisualAllowanceShort(t *testing.T) {
	for _, ids := range [][]int32{{99, 113, 110, 2, 2, 2}, {110, 2, 109, 110, 2, 2, 2}} {
		a := visualAllowance{start: 110, answer: 113, close: 109, limit: 2}
		for _, n := range ids {
			a.commit(n)
		}
		if a.atLimit || !a.finished || a.restrict([]int32{-1, -1, -1, -1}) {
			t.Fatal("natural response changed")
		}
	}
}

func TestVisualAllowanceDraftIsolation(t *testing.T) {
	mlxtest.Run(t, func(t *mlxtest.T) {
		e, g := testDigitGrammar(t, `{"type":"integer"}`)
		_, second := testDigitGrammar(t, `{"type":"integer"}`)
		a := visualAllowance{limit: 1, start: 1, answer: 5, close: 3}
		g.allowance = &a
		all := []*grammar{g, second}
		if errs := e.accept(all, []int32{1, 1}); len(errs) > 0 {
			t.Fatalf("%v", errs)
		}
		if !a.active || a.used != 0 {
			t.Fatal("uncommitted allowance")
		}
		mask := func(target *grammar, draft []int32) []int32 {
			bits := make([]int32, e.words*(1+len(draft)))
			for i := range bits {
				bits[i] = -1
			}
			if _, err := e.fill(target, bits, draft); err != nil {
				t.Fatal(err)
			}
			return bits
		}
		baseline := mask(second, nil)
		speculative := mask(g, []int32{2, 4})
		if speculative[e.words] != int32(1<<3) || speculative[2*e.words] != -1 || a.used != 0 || !slices.Equal(mask(g, nil), baseline) {
			t.Fatalf("a rejected draft changed state: %v", speculative)
		}
		if errs := e.accept(all, []int32{2, 2}); len(errs) > 0 {
			t.Fatalf("%v", errs)
		}
		if mask(g, nil)[0] != int32(1<<3) || mask(second, nil)[0] == int32(1<<3) {
			t.Fatal("wrong row constrained")
		}
		if errs := e.accept(all, []int32{3, 4}); len(errs) > 0 {
			t.Fatalf("%v", errs)
		}
		if !a.atLimit || !a.finished || !slices.Equal(mask(g, nil), mask(second, nil)) {
			t.Fatal("unwanted continuation limit")
		}
	})
}
