package mlxrunner

import (
	"errors"
	"fmt"
	"strings"
)

// fineVisualEffort recognizes only canonical hundredths strictly between
// Inkling's "none" and "minimal". This *internal* experiment changes neither
// the public API nor the shared Ollama renderer. Use the nonzero parser and
// sampler and preserve the output budget. No selection among candidate actions.
func fineVisualEffort(s string) bool {
	return len(s) == 4 && s[:3] == "0.0" && s[3] >= '1' && s[3] <= '9'
}

// Inkling's reference template renders a numerical effort as a decimal in
// a dedicated system frame. Start with the normal "minimal" render (0.1);
// replace only that frame. Reject the request if the versioned frame or the
// exact byte offsets of the known image attachments do not match. Never scan
// user text for image placeholders or rewrite a literal there.
func renderFineVisualEffort(s string, offsets map[int][]int, level string) (string, error) {
	const pre = "<|message_system|><|content_text|>Thinking effort level: "
	const end = "<|end_message|>"
	const from = pre + "0.1" + end
	if !fineVisualEffort(level) || strings.Count(s, from) != 1 || len(offsets) == 0 {
		return "", errors.New("unexpected visual effort frame")
	}
	at := strings.Index(s, from)
	cut := at + len(from)
	for id, positions := range offsets {
		if id < 0 || id >= len(offsets) || len(positions) != 1 {
			return "", errors.New("unexpected visual effort attachments")
		}
		off := positions[0]
		if off < cut || off >= len(s) || !strings.HasPrefix(s[off:], fmt.Sprintf("[img-%d]", id)) {
			return "", errors.New("invalid image position in visual effort frame")
		}
	}
	to := pre + level + end
	for _, positions := range offsets {
		positions[0] += len(to) - len(from)
	}
	return s[:at] + to + s[cut:], nil
}
