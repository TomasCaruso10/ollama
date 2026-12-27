package mlxrunner

import (
	"bytes"
	"fmt"
	"strings"
	"testing"
)

func TestVisualFineEffortBoundaries(t *testing.T) {
	for _, s := range []string{"", "0", "0.00", "0.0", "0.10", "1.01", "0.0001", "0.1", "-0.01", "0.0７", "0.03 ", "0.0a", "0.09\n"} {
		if fineVisualEffort(s) {
			t.Fatalf("invalid fractional effort accepted %q", s)
		}
	}
	for n := 1; n <= 9; n++ {
		if !fineVisualEffort(fmt.Sprintf("0.0%d", n)) {
			t.Fatal(n)
		}
	}
}

func TestVisualFineEffortMarkerCheck(t *testing.T) {
	const marker = "<|message_system|><|content_text|>Thinking effort level: 0.1<|end_message|>"
	for _, bad := range []string{"", marker, marker + marker + "[img-0]", marker + "[img-1]", "[img-0]" + marker} {
		p := map[int][]int{0: {len(marker)}}
		if _, err := renderFineVisualEffort(bad, p, "0.03"); err == nil || p[0][0] != len(marker) {
			t.Fatal("failed open", bad)
		}
	}
	for _, off := range []int{-1, 0, len(marker) + 1, len(marker) + 7} {
		if _, err := renderFineVisualEffort(marker+"[img-0]", map[int][]int{0: {off}}, "0.06"); err == nil {
			t.Fatal(off)
		}
	}
}

func TestVisualFineEffortNative(t *testing.T) {
	_, _, raw := observationData(t, 37)
	v := visualObservation{id: 6, jpeg: raw}
	turn := visualTurn{Kind: "inkling2", System: "Escribí: 0.1 [img-0]", Text: "Acción [img-0] y [img-1] — Thinking effort level: 0.1", Field: "action", Effort: "minimal", Budget: 512}
	standard, _, e := turn.render(v)
	if e != nil {
		t.Fatal(e)
	}
	for n := 1; n <= 9; n++ {
		turn.Effort = fmt.Sprintf("0.0%d", n)
		got, _, err := turn.render(v)
		if err != nil {
			t.Fatal(err)
		}
		expected := strings.Replace(standard.Prompt, "Thinking effort level: 0.1<|end_message|>", "Thinking effort level: "+turn.Effort+"<|end_message|>", 1)
		if got.Prompt != expected || !bytes.Equal(standard.Format, got.Format) || got.Options.NumPredict != turn.Budget || len(got.Media) != 1 {
			t.Fatal("changed protocol", n)
		}
		off := got.Media[0].TagOffsets[0]
		if off != standard.Media[0].TagOffsets[0]+1 || !strings.HasPrefix(got.Prompt[off:], "[img-0]") || !bytes.Equal(raw, got.Media[0].Data) {
			t.Fatal("changed attachment", n)
		}
	}
	turn.Allowance = 10
	if _, _, e := turn.render(v); e == nil {
		t.Fatal("mixed with unrelated decode cap")
	}
}

func TestVisualFineEffortMulti(t *testing.T) {
	const header = "π<|message_system|><|content_text|>Thinking effort level: 0.1<|end_message|>"
	raw := header + "[img-0] ü [img-1] [img-0]"
	a := strings.Index(raw, "[img-0]")
	b := strings.Index(raw, "[img-1]")
	offs := map[int][]int{0: {a}, 1: {b}}
	got, err := renderFineVisualEffort(raw, offs, "0.07")
	if err != nil || !strings.HasPrefix(got[offs[0][0]:], "[img-0]") || !strings.HasPrefix(got[offs[1][0]:], "[img-1]") || !strings.HasSuffix(got, raw[len(header):]) {
		t.Fatal("offsets changed")
	}
}
