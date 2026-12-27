package mlxrunner

import (
	"encoding/json"
	"io"
	"net/http"
	"strings"
	"time"

	"github.com/ollama/ollama/llm"
	"github.com/ollama/ollama/mlx"
)

// visualNext evaluates a complete visual prompt, then returns the greedy
// next token over the entire vocabulary. This is not a candidate scorer,
// a grammar, a chat response or an instruction to execute anything.
func (r *Runner) visualNext() http.HandlerFunc {
	// One running evaluation plus its replacement while cancellation drains.
	gate := make(chan struct{}, 2)
	return func(w http.ResponseWriter, req *http.Request) {
		select {
		case gate <- struct{}{}:
			defer func() { <-gate }()
		default:
			http.Error(w, "vision busy", http.StatusTooManyRequests)
			return
		}
		start := time.Now()
		var input struct {
			PrepareOnly    bool     `json:"prepare_only"`
			TextPrefix     bool     `json:"text_prefix"`
			StreamSteps    int      `json:"stream_steps"`
			Stop           []string `json:"stop"`
			Previous       []int32  `json:"previous"`
			VerifyPrevious bool     `json:"verify_previous"`
			Prompt         string
			Media          []llm.MediaData
		}
		dec := json.NewDecoder(http.MaxBytesReader(w, req.Body, 8<<20))
		dec.DisallowUnknownFields()
		if err := dec.Decode(&input); err != nil || dec.Decode(new(any)) != io.EOF ||
			(input.TextPrefix != (len(input.Media) == 0)) || (input.TextPrefix && !input.PrepareOnly) || len(input.Media) > 16 || len(input.Prompt) == 0 || len(input.Prompt) > 65536 ||
			!validVisualStream(input.StreamSteps, len(input.Previous), input.PrepareOnly, input.Stop) || len(input.Previous) > 128 || (input.PrepareOnly && len(input.Previous) != 0) {
			http.Error(w, "expected a visual prompt", http.StatusBadRequest)
			return
		}
		if len(input.Previous) > 0 && !validVisualContinuation(input.Previous, r.Tokenizer.VocabSize(), r.Tokenizer.IsEOS) {
			http.Error(w, "invalid continuation", http.StatusBadRequest)
			return
		}
		if input.VerifyPrevious && (len(input.Previous) == 0 || len(input.Previous) > visualMaxProvisional || visualStepEnd(false, r.Tokenizer.Decode(input.Previous), input.Stop, false) != "") {
			http.Error(w, "expected an unterminated provisional prefix", http.StatusBadRequest)
			return
		}
		if view, ok := req.Context().Value(visualFrameKey{}).(visualObservation); ok {
			if len(input.Media) != 1 || len(input.Media[0].Data) != 0 || view.id == 0 || len(view.jpeg) == 0 {
				http.Error(w, "expected one empty attachment for session observation", http.StatusBadRequest)
				return
			}
			input.Media[0].Data = view.jpeg
		}
		var pixels int
		for _, m := range input.Media {
			n := previewPixels(m.Data)
			if n == 0 || m.Kind != "image" || len(m.TagOffsets) != 1 {
				http.Error(w, "expected one positioned JPEG per attachment", http.StatusBadRequest)
				return
			}
			pixels += n
		}
		if pixels > 4096*2048 {
			http.Error(w, "too many pixels", http.StatusRequestEntityTooLarge)
			return
		}
		prepared, items, err := r.expandMedia(r.Model.(reusableVision), input.Prompt, input.Media)
		if err != nil || (len(items) == 0) != input.TextPrefix || len(prepared.Tokens) == 0 || len(prepared.Tokens)+len(input.Previous)+max(0, input.StreamSteps-1) > min(prefillChunkSize(), r.contextLength) {
			http.Error(w, "invalid or oversized visual context", http.StatusBadRequest)
			return
		}
		// A revision uses the original token budget, including any revalidated
		// prefix. The proposals are earlier steps from this same session. They
		// replace no prompt tokens and cannot originate in an HTTP header.
		draft, revising := req.Context().Value(visualDraftKey{}).([]int32)
		if revising {
			if len(draft) == 0 || len(draft) > visualMaxProvisional || len(draft) >= input.StreamSteps || len(input.Previous) > 0 || input.VerifyPrevious || !validVisualContinuation(draft, r.Tokenizer.VocabSize(), r.Tokenizer.IsEOS) {
				http.Error(w, "invalid session prefix", http.StatusBadRequest)
				return
			}
			input.Previous = draft
			input.VerifyPrevious = true
		}
		// Keep generated token IDs exact: re-tokenizing a partial UTF-8
		// string can change boundaries. No edit of a running decoder or
		// mutable per-client state: this request owns its entire prefix.
		prepared.Tokens = append(prepared.Tokens, input.Previous...)
		streaming := input.StreamSteps > 0
		if streaming {
			w.Header().Set("Content-Type", "application/x-ndjson")
		}
		for step := 0; step < max(1, input.StreamSteps); step++ {
			if req.Context().Err() != nil {
				return
			}
			if step > 0 {
				start = time.Now()
			}
			// Each scheduler request may drop its own MediaData reference.
			// Retain the prepared pixels only within this bounded HTTP stream.
			owned := items
			if streaming {
				owned = visualStepItems(items)
			}
			n := len(prepared.Tokens)
			if input.PrepareOnly {
				// Save the exact end so the prefix can be extended without sampling.
				prepared.ScorePrefix = n
			}
			ready := time.Now()
			var cached int
			var token int32
			checked, kept := 0, 0
			var queued, projection time.Duration
			var media *requestMedia
			consume := func(hidden *mlx.Array) error {
				if input.PrepareOnly {
					return nil
				}
				start := time.Now()
				if input.VerifyPrevious && step == 0 {
					checked = len(input.Previous)
					var err error
					kept, token, err = r.rebaseVisual(hidden, n, input.Previous)
					projection = time.Since(start)
					return err
				}
				last := hidden.Slice(mlx.Slice(), mlx.Slice(n-1, n), mlx.Slice())
				token = greedyVisualToken(r.Model.Unembed(last))
				projection = time.Since(start)
				return nil
			}
			err = r.scheduleEvaluation(req.Context(), prepared.Tokens, owned, func(slot *batchSlot, peers []*prefixCache) (*evaluationState, error) {
				queued = time.Since(ready)
				p := r.openEvaluation(slot, prepared, owned, consume, peers...)
				p.keepScratch = true
				cached = p.position
				media = p.media
				return p, nil
			})
			if req.Context().Err() != nil {
				return
			}
			if err != nil {
				if step == 0 {
					http.Error(w, "evaluation failed", http.StatusInternalServerError)
				}
				return
			}
			result := map[string]any{
				"cached": cached, "tokens": n,
				"prepare_us": ready.Sub(start).Microseconds(),
				"queue_us":   queued.Microseconds(),
				"eval_us":    (time.Since(ready) - queued).Microseconds(),
			}
			if checked > 0 {
				result["provisional"] = checked
				result["agreed"] = kept
				if revising {
					input.StreamSteps -= kept
				}
				// Never mutate the backing store handed to the prefix cache.
				end := n - checked + kept
				prepared.Tokens = prepared.Tokens[:end:end]
				input.Previous = input.Previous[:kept:kept]
			}
			if input.TextPrefix {
				result["text_prefix"] = true
			}
			// Completion of scheduleEvaluation synchronizes all writes to
			// these counters, including when the HTTP request was canceled.
			if media != nil {
				result["encoded"] = media.encoded
				result["hits"] = media.hits
				if media.profile {
					result["graph_us"] = media.graph.Microseconds()
					result["vision_wait_us"] = media.wait.Microseconds()
					result["state_wait_us"] = media.stateEval.Microseconds()
					result["projection_us"] = projection.Microseconds()
				}
			}
			if !input.PrepareOnly {
				result["token"] = token
				result["text"] = r.Tokenizer.Decode([]int32{token})
				result["eos"] = r.Tokenizer.IsEOS(token)
				ids := input.Previous
				if !r.Tokenizer.IsEOS(token) {
					ids = append(ids, token)
				}
				result["message"] = r.Tokenizer.Decode(ids)
			}
			if !streaming {
				w.Header().Set("Content-Type", "application/json")
				_ = json.NewEncoder(w).Encode(result)
				return
			}
			message := result["message"].(string)
			reason := visualStepEnd(r.Tokenizer.IsEOS(token), message, input.Stop, step+1 == input.StreamSteps)
			result["step"] = step
			result["finish"] = reason
			if json.NewEncoder(w).Encode(result) != nil || http.NewResponseController(w).Flush() != nil || reason != "" {
				return
			}
			input.Previous = append(input.Previous, token)
			prepared.Tokens = append(prepared.Tokens, token)
		}
	}
}

func greedyVisualToken(logits *mlx.Array) int32 {
	return logits.Reshape(-1).Argmax(0, false).AsType(mlx.DTypeInt32).Int()
}

// No vocabulary restriction except valid IDs and the sequence boundary.
func validVisualContinuation(ids []int32, vocab int, eos func(int32) bool) bool {
	for _, id := range ids {
		if id < 0 || int(id) >= vocab || eos(id) {
			return false
		}
	}
	return true
}

// Client-provided message boundaries may stop the stream but never restrict
// the sampled vocabulary or turn a length cutoff into a complete message.
func validVisualStream(steps, previous int, prepare bool, stop []string) bool {
	if steps < 0 || steps > 128 || previous+max(0, steps-1) > 128 || len(stop) > 4 || steps > 0 && prepare || steps == 0 && len(stop) > 0 {
		return false
	}
	for _, s := range stop {
		if len(s) == 0 || len(s) > 64 {
			return false
		}
	}
	return true
}

func visualStepEnd(eos bool, message string, stops []string, atLimit bool) string {
	if eos {
		return "eos"
	}
	for _, stop := range stops {
		if strings.Contains(message, stop) {
			return "stop"
		}
	}
	if atLimit {
		return "length"
	}
	return ""
}

func visualStepItems(items []mediaItem) []mediaItem {
	result := make([]mediaItem, len(items))
	for i, item := range items {
		copyItem := *item.item
		result[i] = item
		result[i].item = &copyItem
	}
	return result
}
