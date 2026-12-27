//go:build linux || darwin

package mlxrunner

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"slices"
	"strings"
	"time"

	"golang.org/x/net/websocket"
)

const terraModel = "gpt-6.1-terra"
const terraKind = "terra"

var errTerraResponse = errors.New("invalid Terra response")

func serveTerra(port int, dir string) error {
	key := os.Getenv("OPENAI_API_KEY")
	info, err := os.Lstat(dir)
	if err != nil || !info.IsDir() || key == "" || strings.IndexFunc(key, func(r rune) bool { return r < 33 || r > 126 }) >= 0 {
		return errors.New("Terra requires OPENAI_API_KEY and an existing ledger directory")
	}
	cfg, err := websocket.NewConfig("wss://api.openai.com/v1/responses", "https://api.openai.com")
	if err != nil {
		return err
	}
	cfg.Header.Set("Authorization", "Bearer "+key)
	addr := fmt.Sprintf("127.0.0.1:%d", port)
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/vision/converse", terraSession(dir, cfg.DialContext))
	server := http.Server{Addr: addr, Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	return server.ListenAndServe()
}

type terraDial func(context.Context) (*websocket.Conn, error)
type terraSessionKey struct{}

// The duplex session still owns admission, cancellation, rewind, and the
// journal. One socket belongs to one stream and never crosses a session.
func terraSession(dir string, dial terraDial) http.HandlerFunc {
	p := visualProvider{kind: terraKind, generate: func(ctx context.Context, in visualInput, progress func(int) error) (visualGeneration, error) {
		peer := ctx.Value(terraSessionKey{}).(*terraPeer)
		return peer.generate(ctx, in, progress)
	}}
	handler := p.session()
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Origin") != "" || r.Header.Get("Content-Type") != "application/x-ndjson" {
			http.Error(w, "expected a native visual stream", http.StatusForbidden)
			return
		}
		peer := &terraPeer{dir: dir, dial: dial}
		defer peer.close()
		handler(w, r.WithContext(context.WithValue(r.Context(), terraSessionKey{}, peer)))
	}
}

type terraPeer struct {
	dir      string
	dial     terraDial
	conn     *websocket.Conn
	previous string
	ticket   uint64
	frames   []uint64
}

func (p *terraPeer) close() {
	if p.conn != nil {
		_ = p.conn.SetDeadline(time.Now())
		_ = p.conn.Close()
	}
	p.conn = nil
	p.previous = ""
	p.ticket = 0
	p.frames = nil
}

// The journal has already checked scope, field, effort, system and ticket.
// Observation IDs never repeat (even after forget). Only extend an exact
// prefix: a sliding window, rollback, or new goal must rebuild from the journal.
func (p *terraPeer) request(in visualInput) (map[string]any, *visualRemote, error) {
	t := in.turn
	if t.Kind != terraKind || (t.Effort != "none" && t.Effort != "low") || t.Budget < 16 || t.Budget > terraMaxOutput || t.Measure || t.Partition != "" || t.Allowance != 0 || t.Headroom != 0 {
		return nil, nil, errInvalidVisualInput
	}
	meta := &visualRemote{Provider: terraKind, Reused: p.conn != nil}
	var ids []uint64
	for _, r := range t.history {
		ids = append(ids, r.observation.id)
	}
	meta.Incremental = p.previous != "" && t.After != 0 && t.After == p.ticket && len(ids) > 0 && slices.Equal(ids, p.frames)
	// Bound both the full and incremental forms against the same reservation.
	size, pixels, start := 0, 0, 1
	for i, m := range in.messages {
		size += len(m.Content)
		for _, image := range m.Images {
			pixels += previewPixels(image)
		}
		if m.Role == "assistant" && meta.Incremental {
			start = i + 1
		}
	}
	if size > 12000 || pixels > 9*800*600 {
		return nil, nil, errInvalidVisualInput
	}
	var items []any
	for _, m := range in.messages[start:] {
		var content any = m.Content
		if len(m.Images) > 0 {
			meta.Images++
			content = []any{map[string]any{"type": "input_image", "detail": "high", "image_url": "data:image/jpeg;base64," + base64.StdEncoding.EncodeToString(m.Images[0])}}
		}
		items = append(items, map[string]any{"role": m.Role, "content": content})
	}
	schema := map[string]any{"type": "object", "properties": map[string]any{t.Field: map[string]string{"type": "string"}}, "required": []string{t.Field}, "additionalProperties": false}
	body := map[string]any{
		"type": "response.create", "model": terraModel, "store": false, "service_tier": "default",
		"instructions": t.System, "input": items, "max_output_tokens": t.Budget,
		"reasoning": map[string]string{"effort": t.Effort},
		"text":      map[string]any{"format": map[string]any{"type": "json_schema", "strict": true, "name": "visual", "schema": schema}},
	}
	if meta.Incremental {
		body["previous_response_id"] = p.previous
	}
	return body, meta, nil
}

type terraAnswer struct {
	ID     string
	Status string
	Model  string
	Error  json.RawMessage
	Usage  struct {
		Input   int  `json:"input_tokens"`
		Output  *int `json:"output_tokens"`
		Details struct {
			Cached *int `json:"cached_tokens"`
		} `json:"input_tokens_details"`
	}
	Incomplete struct{ Reason string } `json:"incomplete_details"`
	Output     []struct {
		Type, Role, Status string
		Content            []struct{ Type, Text string }
	}
}

func (a terraAnswer) result(event string, limit, chunks int) (visualGeneration, error) {
	var g visualGeneration
	u := a.Usage
	if a.ID == "" || (a.Model != terraModel && !strings.HasPrefix(a.Model, terraModel+"-")) || (len(a.Error) > 0 && string(a.Error) != "null") || u.Input < 1 || u.Input > 32000 || u.Output == nil || *u.Output < 0 || *u.Output > limit {
		return g, errTerraResponse
	}
	g.chunks, g.tokens, g.generated, g.cached = chunks, u.Input, *u.Output, u.Details.Cached
	if event == "response.incomplete" && a.Status == "incomplete" && a.Incomplete.Reason == "max_output_tokens" {
		g.truncated = true
		return g, nil
	}
	if event != "response.completed" || a.Status != "completed" {
		return g, errTerraResponse
	}
	for _, item := range a.Output {
		if item.Type == "reasoning" {
			continue
		}
		if item.Type != "message" || item.Role != "assistant" || item.Status != "completed" || len(item.Content) != 1 || item.Content[0].Type != "output_text" || item.Content[0].Text == "" || g.body != "" {
			return visualGeneration{}, errTerraResponse
		}
		g.body = item.Content[0].Text
	}
	if g.body == "" {
		return g, errTerraResponse
	}
	return g, nil
}

func (p *terraPeer) generate(parent context.Context, in visualInput, progress func(int) error) (g visualGeneration, err error) {
	body, meta, err := p.request(in)
	if err != nil {
		return g, err
	}
	ctx, cancel := context.WithTimeout(parent, 45*time.Second)
	defer cancel()
	if p.conn == nil {
		p.conn, err = p.dial(ctx)
		if err != nil {
			if parent.Err() == nil {
				slog.Warn("Terra connection unavailable")
			}
			return g, err
		}
		p.conn.MaxPayloadBytes = 1 << 20
	}
	conn := p.conn
	deadline, _ := ctx.Deadline()
	if err = conn.SetDeadline(deadline); err != nil {
		p.close()
		return g, err
	}
	// An interrupted socket must not feed a trailing terminal to the next job.
	// Wait for the cancellation callback before allowing reuse.
	done := make(chan struct{})
	stop := context.AfterFunc(ctx, func() { _ = conn.SetDeadline(time.Now()); close(done) })
	defer func() {
		if !stop() {
			<-done
		}
		if err != nil || ctx.Err() != nil {
			p.close()
		}
	}()
	slot, err := terraReserve(ctx, p.dir)
	if err != nil {
		if parent.Err() == nil {
			slog.Warn("Terra reservation unavailable")
		}
		return g, err
	}
	defer slot.Close()
	if err = ctx.Err(); err != nil {
		return g, err
	}
	if err = websocket.JSON.Send(conn, body); err != nil {
		return g, err
	}
	var id string
	chunks, total := 0, 0
	for n := 0; n < 2048; n++ {
		var raw string
		if err = websocket.Message.Receive(conn, &raw); err != nil {
			return g, err
		}
		total += len(raw)
		var ev struct {
			Type     string
			Response terraAnswer
		}
		if total > 4<<20 || json.Unmarshal([]byte(raw), &ev) != nil {
			return g, errTerraResponse
		}
		switch ev.Type {
		case "response.created":
			if id != "" || ev.Response.ID == "" {
				return g, errTerraResponse
			}
			id = ev.Response.ID
		case "response.output_text.delta":
			chunks++
			if chunks == 1 || chunks%8 == 0 && chunks <= 288 {
				if err = progress(chunks); err != nil {
					return g, err
				}
			}
		case "response.completed", "response.incomplete":
			if id == "" || ev.Response.ID != id {
				return g, errTerraResponse
			}
			g, err = ev.Response.result(ev.Type, in.turn.Budget, chunks)
			if err != nil {
				return g, err
			}
			g.remote = meta
			p.previous, p.frames = "", nil
			if !g.truncated {
				if _, err = fmt.Fprintf(slot, "%d %d\n", g.tokens, g.generated); err != nil {
					return g, err
				}
				if err = slot.Sync(); err != nil {
					return g, err
				}
				if in.turn.Depth > 0 {
					p.previous = id
					p.ticket, _ = ctx.Value(visualTicketKey{}).(uint64)
					for _, r := range in.turn.history {
						p.frames = append(p.frames, r.observation.id)
					}
					p.frames = append(p.frames, in.observations[len(in.observations)-1].id)
				}
			}
			return g, nil
		case "error", "response.failed", "response.cancelled":
			slog.Warn("Terra generation rejected")
			return g, errTerraResponse
		}
	}
	return g, errTerraResponse
}
