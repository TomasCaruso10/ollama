package mlxrunner

// visualGroups is assembled from this session's receipt-checked
// journal and pinned revision chain, never from client-supplied offsets.
// Each positive entry is a chronological group: transient observations
// followed by one final observation. The last group is the current turn.
type visualGroups struct {
	width [maxVisualHistory + 1]uint8
	ends  historyEnds
}

type visualGroupsKey struct{}

func observationGroups(history []visualRecord, latest visualChanges) visualGroups {
	var result visualGroups
	if len(history) == 0 || len(history) > maxVisualHistory || latest.n > maxVisualChanges {
		return result
	}
	for i, row := range history {
		if row.changes.n > maxVisualChanges {
			return visualGroups{}
		}
		result.width[i] = 1 + row.changes.n
	}
	result.width[len(history)] = 1 + latest.n
	result.ends = journalEnds(history)
	return result
}

// Attach only complete groups. If tokenization split or omitted an item,
// no extra boundaries are admitted. Markers are private plan metadata,
// neither feature identities nor a license to restore state.
func (g visualGroups) attach(items []mediaItem) bool {
	if g.width[0] == 0 || g.width[1] == 0 || g.ends[0] == 0 {
		return false
	}
	n := 0
	for _, span := range g.width {
		if span > maxVisualChanges+1 {
			return false
		}
		n += int(span)
	}
	if len(items) != n {
		return false
	}
	for _, item := range items {
		if item.partition != 0 || item.turnEnd != 0 {
			return false
		}
	}
	begin := 0
	for group, span := range g.width {
		if span == 0 {
			break
		}
		items[begin].partition = visualGrouped
		if group < len(g.ends) && g.width[group+1] != 0 {
			items[begin].turnEnd = g.ends[group]
		}
		begin += int(span)
	}
	return true
}

// Project the first and last token of each whole group onto a small local
// plan. Reuse ordinary history validation, then let planPrefill round any
// snapshot against the actual media items. Never replace the cache keys.
func groupedBoundaries(offsets []int, items []mediaItem, length int) []int {
	if len(items) < 2 || len(items) > (maxVisualChanges+1)*(maxVisualHistory+1) {
		return offsets
	}
	var groups [maxVisualHistory + 1]mediaItem
	count, span, last := 0, 0, 0
	for _, item := range items {
		if item.pos < last || item.length <= 0 || item.pos >= length || item.length > length-item.pos {
			return offsets
		}
		if item.partition == visualGrouped {
			if count >= len(groups) {
				return offsets
			}
			groups[count] = mediaItem{pos: item.pos, turnEnd: item.turnEnd}
			count++
			span = 0
		} else if count == 0 || item.partition != 0 || item.turnEnd != 0 {
			return offsets
		}
		span++
		if span > maxVisualChanges+1 {
			return offsets
		}
		last = item.pos + item.length
		groups[count-1].length = last - groups[count-1].pos
	}
	if count < 2 || groups[count-1].turnEnd != 0 || groups[0].turnEnd == 0 {
		return offsets
	}
	return addVisualBoundaries(offsets, groups[:count], length)
}
