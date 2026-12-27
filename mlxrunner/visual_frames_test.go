package mlxrunner

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"image"
	"image/jpeg"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func observationData(t *testing.T, level uint8) (string, []byte, []byte) {
	t.Helper()
	img := image.NewGray(image.Rect(0, 0, 4, 4))
	for j := range img.Pix {
		img.Pix[j] = level
	}
	var raw bytes.Buffer
	if err := jpeg.Encode(&raw, img, nil); err != nil {
		t.Fatal(err)
	}
	key := fmt.Sprintf("%x", sha256.Sum256(raw.Bytes()))
	body, err := json.Marshal(map[string]any{"sha256": key, "jpeg": raw.Bytes()})
	if err != nil {
		t.Fatal(err)
	}
	return key, body, raw.Bytes()
}

func TestVisualObservationWindow(t *testing.T) {
	s, p, _ := observationData(t, 30)
	partial := []byte(fmt.Sprintf(`{"sha256":%q}`, s))
	var views, other visualFrames
	if _, ok := views.observe(1, partial); ok {
		t.Fatal("repeat without input")
	}
	first, ok := views.observe(1, p)
	if !ok || first.sha != s {
		t.Fatal("bad accept")
	}
	if _, ok := other.get(1); ok {
		t.Fatal("other session has image")
	}
	if _, ok := views.observe(1, p); ok {
		t.Fatal("id reused")
	}
	for j := 2; j <= 1+sessionFrameWindow; j++ {
		v, ok := views.observe(uint64(j), partial)
		if !ok || &v.jpeg[0] != &first.jpeg[0] {
			t.Fatal("wrong repeat")
		}
	}
	if _, ok := views.get(1); ok {
		t.Fatal("retained evicted id")
	}
	if _, ok := views.get(2); !ok {
		t.Fatal("wrong eviction")
	}
	_, _, different := observationData(t, 230)
	for _, invalid := range []any{map[string]any{"sha256": s, "jpeg": different}, map[string]any{"sha256": s, "jpeg": []byte("invalid")}, map[string]any{"sha256": s, "extra": 1}, map[string]any{"sha256": "wrong"}, map[string]any{"sha256": s, "jpeg": make([]byte, sessionFrameMax+1)}} {
		b, _ := json.Marshal(invalid)
		if _, ok := views.observe(999, b); ok {
			t.Fatal("invalid observation")
		}
	}
	for raw, want := range map[string]bool{
		`{"op":"observe","frame":3,"payload":{}}`:        true,
		`{"op":"observe","frame":0,"payload":{}}`:        false,
		`{"op":"observe","id":2,"frame":1,"payload":{}}`: false,
		`{"op":"end","frame":7}`:                         false,
		`{"op":"cancel","id":1,"frame":2}`:               false,
	} {
		if _, ok := decodeVisualCommand([]byte(raw)); ok != want {
			t.Errorf("accepted %s: %v", raw, ok)
		}
	}
}

func TestVisualObservationDuringDecode(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 6*time.Second)
	defer cancel()
	in := make(chan visualCommand, 16)
	out := make(chan visualUpdate, 32)
	done := make(chan struct{})
	a, old, _ := observationData(t, 0)
	b, newer, _ := observationData(t, 255)
	go func() {
		defer close(done)
		serveVisualSession(ctx, in, func(ev visualUpdate) bool { out <- ev; return true }, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			v := r.Context().Value(visualFrameKey{}).(visualObservation)
			fmt.Fprintf(w, "{\"step\":0,\"finish\":\"\",\"message\":%q}\n", v.sha)
			if v.id == 1 {
				<-r.Context().Done()
			}
			fmt.Fprintf(w, "{\"step\":1,\"finish\":\"stop\",\"message\":%q}\n", v.sha)
		}))
	}()
	want := func(name string, id, frame uint64) visualUpdate {
		t.Helper()
		select {
		case v := <-out:
			if v.Event != name || v.ID != id || v.Frame != frame {
				t.Fatalf("want %s id %d frame %d got %+v", name, id, frame, v)
			}
			return v
		case <-ctx.Done():
			t.Fatal("timeout")
		}
		return visualUpdate{}
	}
	in <- visualCommand{Op: "observe", Frame: 1, Payload: old}
	if want("observed", 0, 1).SHA != a {
		t.Fatal("wrong ack")
	}
	in <- visualCommand{Op: "next", ID: 3, Frame: 1, Payload: []byte("{}")}
	want("accepted", 3, 1)
	if !bytes.Contains(want("step", 3, 1).Body, []byte(a)) {
		t.Fatal("old token")
	}
	in <- visualCommand{Op: "observe", Frame: 2, Payload: newer}
	if want("observed", 0, 2).SHA != b {
		t.Fatal("wrong second ack")
	}
	in <- visualCommand{Op: "next", ID: 4, Frame: 2, Payload: []byte("{}")}
	want("discard", 3, 1)
	want("accepted", 4, 2)
	want("step", 4, 2)
	if !bytes.Contains(want("result", 4, 2).Body, []byte(b)) {
		t.Fatal("mixed frames")
	}
	in <- visualCommand{Op: "next", ID: 5, Frame: 3, Payload: []byte("{}")}
	want("invalid", 5, 3)
	<-done
}

func TestVisualObservationRejectMixedAttachments(t *testing.T) {
	_, _, data := observationData(t, 3)
	v := visualObservation{id: 1, jpeg: data}
	h := (&Runner{}).visualNext()
	for _, body := range []string{`{"Prompt":"[img-0]","Media":[{"id":0,"Kind":"image","tag_offsets":[0],"data":"WA=="}]}`, `{"Prompt":"x","prepare_only":true,"text_prefix":true}`, `{"Prompt":"[img-0]","Media":[{},{}]}`} {
		w := httptest.NewRecorder()
		h(w, httptest.NewRequestWithContext(withVisualFrame(t.Context(), v), "POST", "/v1/vision/next", bytes.NewBufferString(body)))
		if w.Code != 400 {
			t.Errorf("expected mixed input rejection %d", w.Code)
		}
	}
}
