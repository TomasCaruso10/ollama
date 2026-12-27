package mlxrunner

import (
	"encoding/json"
	"slices"
	"strings"
	"testing"
	"time"
)

func TestVisualReplayNoLookahead(t *testing.T) {
	for _, item := range []struct{ past, want []int32 }{
		{nil, nil},
		{[]int32{7, 8, 7, 8}, nil},
		{[]int32{7, 8, 1, 7, 8}, []int32{1}},
		{[]int32{7, 8, 1, 7, 8, 2, 7, 8}, []int32{2}},
		{[]int32{7, 8, 9, 10, 11, 8, 9, 2, 7, 8, 9}, []int32{10, 11, 8, 9}},
	} {
		if got := visualContinuation(item.past, 2, 4); !slices.Equal(got, item.want) {
			t.Errorf("prefix %v got %v want %v", item.past, got, item.want)
		}
	}
}

func TestVisualReplayCounts(t *testing.T) {
	for _, rows := range [][]int32{
		nil, {1}, {1, 2, 3, 4, 5, 6, 7, 8},
		slices.Repeat([]int32{7, 8, 9, 10, 11, 12, 13, 14}, 64),
	} {
		before := slices.Clone(rows)
		for _, width := range []int{2, 3, 4} {
			r := countVisualReplay(rows, width)
			if r.Rounds+r.Matched != len(rows) || r.Verified < r.Matched || r.Verified > 4*r.Rounds || !slices.Equal(before, rows) {
				t.Fatal("incorrect accounting", r)
			}
			if (len(rows) > 100) != (r.Matched > 0) {
				t.Fatal("unexpected repeat count", r)
			}
		}
	}
}

func TestVisualCostNoExtraIDs(t *testing.T) {
	req := &batchRequest{
		queueTime: time.Second, session: &cacheSession{outputs: []int32{120113, 120113, 120114, 120113, 120113, 120114, 120115}},
		output: &generationOutput{generated: 5}, media: &requestMedia{encoded: 1, hits: 2},
	}
	info := measureVisualCost(req)
	if info.Admission != 1000000 || info.Encoded != 1 || info.Reused != 2 || info.Replay[0].Rounds != 5 {
		t.Fatal("accounting", info)
	}
	data, err := json.Marshal(info)
	if err != nil || strings.Contains(string(data), "12011") {
		t.Fatal("unexpected token identifiers")
	}
}
