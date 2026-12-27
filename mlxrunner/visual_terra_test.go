//go:build linux || darwin

package mlxrunner

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"golang.org/x/net/websocket"
)

func TestVisualTerraSession(t *testing.T) {
	var sockets, requests atomic.Int32
	bodies := make(chan map[string]any, 10)
	upstream := httptest.NewServer(websocket.Handler(func(ws *websocket.Conn) {
		sockets.Add(1)
		_ = ws.SetDeadline(time.Now().Add(10 * time.Second))
		for {
			var body map[string]any
			if websocket.JSON.Receive(ws, &body) != nil {
				return
			}
			bodies <- body
			n := requests.Add(1)
			id := fmt.Sprintf("resp_%d", n)
			_ = websocket.JSON.Send(ws, map[string]any{"type": "response.created", "response": map[string]string{"id": id}})
			_ = websocket.JSON.Send(ws, map[string]any{"type": "response.output_text.delta", "delta": "PRIVATE"})
			if n == 2 || n == 4 {
				// Hold an actual blocked read until the provider disconnects.
				var raw string
				if websocket.Message.Receive(ws, &raw) == nil {
					t.Error("new turn on cancelled socket")
				}
				return
			}
			_ = websocket.Message.Send(ws, fmt.Sprintf(`{"type":"response.completed","response":{"id":%q,"status":"completed","model":"gpt-6.1-terra","output":[{"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":"{\"action\":\"DONE\"}"}]}],"usage":{"input_tokens":700,"output_tokens":9}}}`, id))
		}
	}))
	defer upstream.Close()
	cfg, err := websocket.NewConfig("ws"+strings.TrimPrefix(upstream.URL, "http"), "http://localhost")
	if err != nil {
		t.Fatal(err)
	}
	dir := t.TempDir()
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/vision/converse", terraSession(dir, cfg.DialContext))
	srv := httptest.NewServer(mux)
	defer srv.Close()
	ctx, cancel := context.WithTimeout(t.Context(), 8*time.Second)
	defer cancel()
	reader, writer := io.Pipe()
	defer writer.Close()
	req, _ := http.NewRequestWithContext(ctx, "POST", srv.URL+"/v1/vision/converse", reader)
	req.Header.Set("Content-Type", "application/x-ndjson")
	req.Header.Set("X-Ollama-Visual-Rewind", "1")
	resp, err := srv.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	in, out := json.NewDecoder(resp.Body), json.NewEncoder(writer)
	send := func(c visualCommand) {
		t.Helper()
		if err := out.Encode(c); err != nil {
			t.Fatal(err)
		}
	}
	expect := func(name string, id uint64) visualUpdate {
		t.Helper()
		var m visualUpdate
		if err := in.Decode(&m); err != nil || m.Event != name || m.ID != id || bytes.Contains(m.Body, []byte("PRIVATE")) {
			t.Fatalf("want %s/%d got %+v %v", name, id, m, err)
		}
		return m
	}
	observe := func(n uint64) {
		t.Helper()
		_, pic, _ := observationData(t, uint8(n))
		send(visualCommand{Op: "observe", Frame: n, Payload: pic})
		expect("observed", 0)
	}
	offer := func(n, after uint64) {
		t.Helper()
		data, _ := json.Marshal(visualTurn{Kind: terraKind, Text: fmt.Sprint("goal ", n), System: "system", Scope: "desk", Effort: "none", Field: "action", Depth: 1, Changes: 1, After: after, Budget: 192})
		send(visualCommand{Op: "next", ID: n, Frame: n, Payload: data})
		expect("accepted", n)
	}
	check := func(prev string, count int) {
		t.Helper()
		select {
		case b := <-bodies:
			if b["store"] != false || b["model"] != terraModel || b["type"] != "response.create" || b["instructions"] != "system" || b["tools"] != nil || prev == "" && b["previous_response_id"] != nil || prev != "" && b["previous_response_id"] != prev {
				t.Fatal("wrong chain or transport")
			}
			data, _ := json.Marshal(b["input"])
			if bytes.Count(data, []byte("data:image/jpeg;base64,")) != count || bytes.Contains(data, []byte("PRIVATE")) {
				t.Fatal("wrong images")
			}
		case <-ctx.Done():
			t.Fatal(ctx.Err())
		}
	}
	expect("ready", 0)
	observe(1)
	offer(1, 0)
	expect("step", 1)
	expect("result", 1)
	check("", 1)
	observe(2)
	offer(2, 1)
	expect("step", 2)
	check("resp_1", 1)
	observe(3)
	send(visualCommand{Op: "revise", ID: 3, Parent: 2, Frame: 3})
	expect("discard", 2)
	expect("accepted", 3)
	expect("step", 3)
	ev := expect("result", 3)
	if !bytes.Contains(ev.Body, []byte(`"changes":[2]`)) || !bytes.Contains(ev.Body, []byte(`"memory":[[1,1]]`)) {
		t.Fatal(string(ev.Body))
	}
	check("", 3)
	observe(4)
	offer(4, 3)
	expect("step", 4)
	check("", 3)
	send(visualCommand{Op: "cancel", ID: 4})
	expect("discard", 4)
	expect("cancel_ack", 4)
	observe(5)
	offer(5, 0)
	expect("step", 5)
	expect("result", 5)
	check("", 1)
	send(visualCommand{Op: "forget"})
	expect("forgotten", 5)
	observe(6)
	offer(6, 5)
	if expect("error", 6).Status != 409 {
		t.Fatal("lost barrier")
	}
	observe(7)
	offer(7, 0)
	expect("step", 7)
	expect("result", 7)
	check("", 1)
	send(visualCommand{Op: "end"})
	expect("bye", 0)
	if sockets.Load() != 3 || requests.Load() != 6 {
		t.Fatalf("sockets %d requests %d", sockets.Load(), requests.Load())
	}
	for i, want := range []int{1, 10, 1, 10, 1, 1} {
		data, err := os.ReadFile(filepath.Join(dir, fmt.Sprintf("%03d.slot", i+1)))
		if err != nil || terraCharge(string(data)) != want {
			t.Fatalf("receipt %d: %q %v", i+1, data, err)
		}
	}
}

func TestVisualTerraBudget(t *testing.T) {
	for raw, want := range map[string]int{"": 10, terraReceipt: 10, terraReceipt + "700 9\n": 1, terraReceipt + "32000 192\n": 7, terraReceipt + "0 9\n": 10, terraReceipt + "701 8": 10, terraReceipt + "701 8\nextra": 10, terraReceipt + "700 193\n": 10} {
		if terraCharge(raw) != want {
			t.Errorf("%q", raw)
		}
	}
	dir := t.TempDir()
	for i := 1; i < 100; i++ {
		if err := os.WriteFile(filepath.Join(dir, fmt.Sprintf("%03d.slot", i)), []byte(terraReceipt), 0600); err != nil {
			t.Fatal(err)
		}
	}
	results := make(chan error, 4)
	for range 4 {
		go func() {
			f, err := terraReserve(t.Context(), dir)
			if f != nil {
				f.Close()
			}
			results <- err
		}()
	}
	successes := 0
	for range 4 {
		if err := <-results; err == nil {
			successes++
		} else if !errors.Is(err, errTerraBudget) {
			t.Fatal(err)
		}
	}
	if successes != 1 {
		t.Fatalf("reservations: %d", successes)
	}
}

func TestVisualTerraTerminals(t *testing.T) {
	const good = `{"id":"resp_1","model":"gpt-6.1-terra","usage":{"input_tokens":410,"output_tokens":16},"status":"completed","output":[{"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":"ok"}]}]}`
	for _, bad := range []string{"refusal", "function_call", "wrong model", "too many tokens", "failed", "tool"} {
		from, to := map[string]string{"refusal": "output_text", "function_call": "message", "wrong model": terraModel, "too many tokens": "16", "failed": "completed", "tool": "assistant"}[bad], bad
		if bad == "too many tokens" {
			to = "512"
		}
		var a terraAnswer
		if err := json.Unmarshal([]byte(strings.Replace(good, from, to, 1)), &a); err != nil {
			t.Fatal(err)
		}
		if _, err := a.result("response.completed", 192, 1); err == nil {
			t.Errorf("accepted %s", bad)
		}
	}
	var a terraAnswer
	if err := json.Unmarshal([]byte(good), &a); err != nil {
		t.Fatal(err)
	}
	a.Status = "incomplete"
	a.Incomplete.Reason = "max_output_tokens"
	g, err := a.result("response.incomplete", 192, 1)
	if err != nil || !g.truncated || g.body != "" {
		t.Fatal("leaked partial")
	}
}

func TestVisualTerraTicketBoundary(t *testing.T) {
	_, _, raw := observationData(t, 1)
	old := visualObservation{id: 1, jpeg: raw}
	turn := visualTurn{Kind: terraKind, Text: "goal", Effort: "none", Budget: 192, Field: "action", After: 2, Depth: 1, history: []visualRecord{{id: 2, observation: old, message: "DONE", text: "prior"}}}
	in, err := turn.input(terraKind, visualObservation{id: 2, jpeg: raw})
	if err != nil {
		t.Fatal(err)
	}
	p := terraPeer{previous: "unconfirmed", ticket: 1, frames: []uint64{1}}
	body, m, err := p.request(in)
	if err != nil || m.Incremental || m.Images != 2 || body["previous_response_id"] != nil {
		t.Fatal("ticket mismatch")
	}
	for _, option := range []func(*visualTurn){
		func(t *visualTurn) { t.Measure = true }, func(t *visualTurn) { t.Effort = "minimal" }, func(t *visualTurn) { t.Headroom = 1 }, func(t *visualTurn) { t.Allowance = 1 }, func(t *visualTurn) { t.Budget = 512 }, func(t *visualTurn) { t.Partition = "before" },
	} {
		in.turn = turn
		option(&in.turn)
		if _, _, err := p.request(in); !errors.Is(err, errInvalidVisualInput) {
			t.Error("accepted unsupported local option")
		}
	}
}
