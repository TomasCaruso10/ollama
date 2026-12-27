package mlxrunner

import "slices"

// Cost profiling is opt-in on the internal converse transport only. The
// runner already holds the sequence in cacheSession; only aggregate counters
// cross the channel. No proposed token reaches the sampler or another request.
type visualCostKey struct{}

type visualCost struct {
	Allowance   int             `json:"allowance,omitempty"`
	AtLimit     bool            `json:"at_limit,omitempty"`
	Prepare     int64           `json:"prepare_us"`
	Admission   int64           `json:"queue_us"`
	VisualWait  int64           `json:"vision_wait_us"`
	VisualGraph int64           `json:"vision_graph_us"`
	Encoded     int             `json:"encoded"`
	Reused      int             `json:"reused"`
	Barrier     bool            `json:"barrier"`
	Replay      [3]visualReplay `json:"replay"`
}

type visualReplay struct {
	Width    int `json:"width"`
	Rounds   int `json:"rounds"`
	Verified int `json:"proposed"`
	Matched  int `json:"matched"`
}

// visualContinuation returns a continuation entirely inside a *consumed*
// prefix. Longest suffix (then most recent) first. No overlap with its
// own match and no consulted future IDs. No state across observations.
func visualContinuation(history []int32, width, limit int) []int32 {
	if width < 2 || width > 8 || limit < 1 || limit > 8 {
		return nil
	}
	for n := min(8, (len(history)-1)/2); n >= width; n-- {
		end := len(history) - n
		for index := end - n - 1; index >= 0; index-- {
			if history[index] == history[end] && slices.Equal(history[index:index+n], history[end:]) {
				return history[index+n : min(index+n+limit, end)]
			}
		}
	}
	return nil
}

// Replay measures a best-case reduction in decode rounds, not a speedup.
// Each prefix is compared against the actual target continuation, followed
// by one normal token. This assumes the grouped forward is free, with
// unchanged logits. Real snapshot rollback and MoE width effects cost time.
func countVisualReplay(ids []int32, width int) visualReplay {
	v := visualReplay{Width: width}
	for at := 0; at < len(ids); {
		v.Rounds++
		p := visualContinuation(ids[:at], width, min(4, len(ids)-at-1))
		v.Verified += len(p)
		for _, id := range p {
			if ids[at] != id {
				break
			}
			at++
			v.Matched++
		}
		at++
	}
	return v
}

func measureVisualCost(r *batchRequest) visualCost {
	info := visualCost{Prepare: r.request.prepareTime.Microseconds(), Admission: r.queueTime.Microseconds()}
	if r.grammar != nil && r.grammar.allowance != nil {
		info.Allowance = r.grammar.allowance.limit
		info.AtLimit = r.grammar.allowance.atLimit
	}
	if m := r.media; m != nil {
		info.Encoded, info.Reused = m.encoded, m.hits
		info.Barrier = m.profile
		info.VisualWait, info.VisualGraph = m.wait.Microseconds(), m.graph.Microseconds()
	}
	// Drop any sampled but un-emitted lookahead. Even malformed internal
	// state cannot make this profile read an unbounded sequence.
	n := min(512, len(r.session.outputs), max(0, r.output.generated))
	for i, width := range []int{2, 3, 4} {
		info.Replay[i] = countVisualReplay(r.session.outputs[:n], width)
	}
	return info
}
