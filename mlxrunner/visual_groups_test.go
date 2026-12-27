package mlxrunner

import (
	"slices"
	"testing"

	"github.com/ollama/ollama/mlxrunner/model"
)

func TestVisualGroupPositions(t *testing.T) {
	observations := []visualRecord{
		{id: 1, first: 1, tokens: 100, changes: visualChanges{n: 2}},
		{id: 2, first: 1, tokens: 200, changes: visualChanges{n: 1}},
	}
	var items []mediaItem
	for _, pos := range []int{8, 28, 48, 120, 140, 231, 251, 271} {
		items = append(items, mediaItem{pos: pos, length: 10, item: &model.PreparedItem{}})
	}
	g := observationGroups(observations, visualChanges{n: 2})
	original := slices.Clone(items)
	if !g.attach(items) || items[0].turnEnd != 100 || items[3].turnEnd != 200 || items[5].turnEnd != 0 {
		t.Fatal("bad grouping")
	}
	if got := planPrefill(300, items); !slices.Equal(got, []int{96, 99, 196, 199, 296, 299}) {
		t.Fatalf("missing full groups: %v", got)
	}
	if got := planPrefill(300, original); !slices.Equal(got, []int{296, 299}) {
		t.Fatalf("changed ordinary plan: %v", got)
	}
	if g.attach(items) {
		t.Fatal("double tagging")
	}
	if g.attach(original[:7]) || original[0].partition != 0 {
		t.Fatal("accepted truncated group")
	}
	for _, invalid := range []visualChanges{{n: 3}, {n: 255}} {
		if observationGroups(observations, invalid).attach(original) {
			t.Fatal("invalid changes")
		}
	}
	observations[1].gap = true
	gap := observationGroups(observations, visualChanges{n: 2})
	if !gap.attach(original) {
		t.Fatal("missing anchor")
	}
	if got := planPrefill(300, original); !slices.Equal(got, []int{96, 99, 296, 299}) {
		t.Fatalf("borrowed noncontinuous offset %v", got)
	}
}

func TestVisualGroupedRejectsSplitItems(t *testing.T) {
	items := []mediaItem{{pos: 10, length: 40}, {pos: 65, length: 22}, {pos: 117, length: 18}}
	for i := range items {
		items[i].item = &model.PreparedItem{}
	}
	// The first screen ends at 50, but the group ends at 87.
	for _, end := range []int{0, 45, 70, 89, 90, 118, 202} {
		copyItems := slices.Clone(items)
		g := visualGroups{width: [3]uint8{2, 1, 0}, ends: historyEnds{end, 0}}
		g.attach(copyItems)
		if got := planPrefill(200, copyItems); !slices.Equal(got, []int{196, 199}) {
			t.Fatalf("offset %d split a group: %v", end, got)
		}
	}
	for _, bad := range [][]mediaItem{
		{{pos: 10, length: 40, partition: visualGrouped, turnEnd: 100}, {pos: 44, length: 5}, {pos: 150, length: 30, partition: visualGrouped}},
		{{pos: 10, length: 2, partition: visualGrouped, turnEnd: 100}, {pos: 20, length: 2}, {pos: 30, length: 2}, {pos: 40, length: 2}, {pos: 150, length: 10, partition: visualGrouped}},
		{{pos: 5, length: 5, partition: visualGrouped, turnEnd: 100}, {pos: 30, length: 1, turnEnd: 70}, {pos: 150, length: 12, partition: visualGrouped}},
		{{pos: 10, length: 3, partition: visualGrouped, turnEnd: 100}, {pos: 130, length: 9}},
	} {
		if got := groupedBoundaries([]int{3}, bad, 200); !slices.Equal(got, []int{3}) {
			t.Fatalf("invalid markers returned %v", got)
		}
	}
}

func TestVisualGroupRestoreOnlySameOrderedInputs(t *testing.T) {
	env := newRecurrentEnv()
	pc := env.pc
	pc.alignPrefill = true
	t.Cleanup(pc.close)
	part := func(p int, id uint32) mediaItem {
		return mediaItem{pos: p, length: 10, fold: 1<<31 | id, item: &model.PreparedItem{}}
	}
	a, b, c, d, e := part(12, 1), part(30, 2), part(55, 3), part(126, 4), part(242, 5)
	firstHistory := visualGroups{width: [3]uint8{3, 1, 0}, ends: historyEnds{100, 0}}
	complete := visualGroups{width: [3]uint8{3, 1, 1}, ends: historyEnds{100, 200}}
	for index, tc := range []struct {
		items                    []mediaItem
		groups                   visualGroups
		length, minimum, maximum int
	}{
		{[]mediaItem{a, b, c}, visualGroups{}, 100, 0, 0},
		{[]mediaItem{a, b, c, d}, firstHistory, 200, 96, 99},
		{[]mediaItem{a, b, c, d, e}, complete, 300, 196, 199},
		{[]mediaItem{a, b, c, part(126, 7), e}, complete, 300, 96, 99},
		{[]mediaItem{a, part(30, 8), c, d, e}, complete, 300, 0, 0},
		{[]mediaItem{part(12, 3), b, part(55, 1), d, e}, complete, 300, 0, 0},
	} {
		if tc.groups.attach(tc.items) != (index > 0) {
			t.Errorf("group tagging %d", index)
		}
		in := slices.Repeat([]int32{7}, tc.length)
		s := pc.begin(in, tc.items)
		count := len(in) - len(s.remaining)
		if count < tc.minimum || count > tc.maximum {
			t.Errorf("case %d restored %d", index, count)
		}
		finishAlignedPrefill(s)
	}
}
