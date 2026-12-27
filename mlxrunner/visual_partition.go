package mlxrunner

// Only visualComplete can opt its internal completion into these private
// boundaries. Neither wire changes nor transport headers enable them on
// ordinary chat. Inkling's routed experts can choose differently when a
// batch width changes: always schedule and tag the new plan before lookup.
type visualPartition uint8
type visualPartitionKey struct{}

const (
	visualBefore visualPartition = iota + 1
	visualBoth
	visualGrouped
)

// A single complete visual item separates one reusable instruction prefix
// and a variable question/history suffix. No crop, token substitution or
// attempt to reuse positions inside a non-causal item.
func addVisualBoundaries(offsets []int, items []mediaItem, length int) []int {
	if len(items) > 1 && items[0].partition == visualGrouped {
		return groupedBoundaries(offsets, items, length)
	}
	if len(items) > 1 && len(items) <= maxVisualHistory+1 && items[0].turnEnd > 0 {
		// Reproduce only complete earlier input batches; a mark never
		// authorizes reuse. The real trie keys (including ordered widths
		// and media) and restorable states must still match independently.
		through := len(items) - 1
		if through == 2 && items[1].turnEnd == 0 {
			// The anchor survives a rolling-window eviction, not the
			// suffix. Do not invent positions for a missing batch.
			through = 1
		}
		for k, v := range items[:through] {
			if v.pos < 0 || v.length <= 0 || v.turnEnd < 5 || v.turnEnd-4 < v.pos+v.length || v.turnEnd > items[k+1].pos || v.turnEnd >= length {
				return offsets
			}
		}
		for _, v := range items[:through] {
			offsets = append(offsets, prefillSnapshotOffsets(v.turnEnd)...)
			offsets = append(offsets, v.turnEnd-1)
		}
		return offsets
	}
	if len(items) != 1 {
		return offsets
	}
	v := items[0]
	if (v.partition != visualBefore && v.partition != visualBoth) || v.pos < 0 || v.length < 1 || v.pos > length-v.length {
		return offsets
	}
	if v.pos > 0 && v.pos < length-1 {
		offsets = append(offsets, v.pos)
	}
	if end := v.pos + v.length; v.partition == visualBoth && end < length-1 {
		offsets = append(offsets, end)
	}
	return offsets
}
