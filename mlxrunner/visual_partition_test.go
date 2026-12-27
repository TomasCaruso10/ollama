package mlxrunner

import (
	"slices"
	"testing"

	"github.com/ollama/ollama/mlxrunner/model"
)

func TestVisualPrefillPartition(t *testing.T) {
	v := mediaItem{pos: 160, length: 300, fold: 1 << 31, item: &model.PreparedItem{}}
	both := v
	both.partition = visualBoth
	before := v
	before.partition = visualBefore
	for _, tc := range []struct {
		desc   string
		items  []mediaItem
		wanted []int
	}{
		{"ordinary", []mediaItem{v}, []int{596, 599}},
		{"two segments", []mediaItem{before}, []int{160, 596, 599}},
		{"three segments", []mediaItem{both}, []int{160, 460, 596, 599}},
		{"no image", nil, []int{596, 599}},
		{"unknown partition", []mediaItem{{partition: 9, pos: 160, length: 300, item: v.item}}, []int{596, 599}},
	} {
		if got := planPrefill(600, tc.items); !slices.Equal(got, tc.wanted) {
			t.Errorf("%s: %v", tc.desc, got)
		}
	}
	for _, length := range []int{461, 462, 463, 464, 465, 470, 3000} {
		p := planPrefill(length, []mediaItem{both})
		last := 0
		for _, k := range p {
			if k <= last || k >= length || (k > 160 && k < 460) {
				t.Fatalf("invalid batch: %v", p)
			}
			last = k
		}
	}
}

func TestVisualJournalPlanRestoresMatchingBatches(t *testing.T) {
	newItem := func(pos, n int, media uint32, end int) mediaItem {
		return mediaItem{pos: pos, length: n, item: &model.PreparedItem{}, fold: 1<<31 | media, turnEnd: end}
	}
	a, b, c := newItem(20, 20, 1, 100), newItem(120, 20, 2, 200), newItem(245, 20, 3, 0)
	if got := planPrefill(300, []mediaItem{a, b, c}); !slices.Equal(got, []int{96, 99, 196, 199, 296, 299}) {
		t.Fatalf("history plan %v", got)
	}
	for _, bad := range []int{0, 25, 39, 43, 121, 17000} {
		v := a
		v.turnEnd = bad
		if got := planPrefill(300, []mediaItem{v, b, c}); !slices.Equal(got, []int{296, 299}) {
			t.Fatalf("bad plan %d: %v", bad, got)
		}
	}
	pc := newRecurrentEnv().pc
	pc.alignPrefill = true
	t.Cleanup(pc.close)
	for k, row := range []struct {
		items            []mediaItem
		length           int
		lead             int32
		minimum, maximum int
	}{
		{[]mediaItem{newItem(20, 20, 1, 0)}, 100, 7, 0, 0},
		{[]mediaItem{a, newItem(120, 20, 2, 0)}, 200, 7, 96, 99},
		{[]mediaItem{a, b, c}, 300, 7, 196, 199},
		{[]mediaItem{a, newItem(120, 20, 4, 200), c}, 300, 7, 96, 99},
		{[]mediaItem{newItem(20, 20, 6, 100), b, c}, 300, 7, 0, 0},
		{[]mediaItem{a, b, c}, 300, 8, 0, 0},
	} {
		in := slices.Repeat([]int32{7}, row.length)
		in[0] = row.lead
		session := pc.begin(in, row.items)
		got := len(in) - len(session.remaining)
		if got < row.minimum || got > row.maximum {
			t.Errorf("case %d restored %d", k, got)
		}
		finishAlignedPrefill(session)
	}
}

func TestVisualJournalStopsAfterEviction(t *testing.T) {
	first := visualRecord{id: 1, first: 1, tokens: 100}
	second := visualRecord{id: 2, first: 1, tokens: 200}
	third := visualRecord{id: 3, first: 1, tokens: 302}
	if got := journalEnds([]visualRecord{first, second}); got[0] != 100 || got[1] != 200 {
		t.Fatal("lost prefix")
	}
	for _, bad := range [][]visualRecord{{second, third}, {first, first}, {first, second, third}, {first, {first: 1, tokens: 1 << 21}}} {
		if got := journalEnds(bad); got != (historyEnds{}) {
			t.Fatal("stale offsets", got)
		}
	}
}

func TestVisualPartitionRestoresOnlyEvaluatedBoundaries(t *testing.T) {
	pc := newRecurrentEnv().pc
	pc.alignPrefill = true
	t.Cleanup(pc.close)
	for n, tc := range []struct {
		mode         visualPartition
		lead         int32
		picture      uint32
		length, want int
	}{
		{visualBoth, 1, 2, 100, 0},
		{visualBoth, 1, 2, 102, 60},
		{visualBoth, 1, 3, 105, 20},
		{visualBoth, 2, 3, 109, 0},
		{visualBefore, 2, 3, 110, 20},
		{visualBefore, 2, 4, 106, 20},
		{0, 2, 4, 106, 0},
	} {
		in := slices.Repeat([]int32{9}, tc.length)
		in[0] = tc.lead
		v := mediaItem{partition: tc.mode, pos: 20, length: 40, item: &model.PreparedItem{}, fold: 1<<31 | tc.picture}
		s := pc.begin(in, []mediaItem{v})
		if got := len(in) - len(s.remaining); got != tc.want {
			t.Errorf("trial %d reused %d positions, want %d", n, got, tc.want)
		}
		finishAlignedPrefill(s)
	}
}
