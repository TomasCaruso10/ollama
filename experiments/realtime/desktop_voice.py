"""AirStick Preview input for continuous desktop control. No chat or model client."""

import queue
import sys
import threading
from pathlib import Path


def load_audio(path):
    # The recognizer and capture lock are those of the installed Preview.
    # Load only the audio and transcript helpers, never the F9 chat relay.
    path = Path(path).resolve(strict=True)
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
    import f9_audio
    import f9_turn

    for module in (f9_audio, f9_turn):
        if Path(module.__file__).resolve().parent != path:
            raise ImportError("unexpected audio module")
    return f9_audio, f9_turn.Fragments


class Voice:
    """One activation. Capture must remain responsive while ASR is decoding."""

    def __init__(self, source, interrupt):
        self.source = source
        self.interrupt = interrupt
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.clips = queue.Queue(maxsize=16)
        self.events = queue.SimpleQueue()
        self.latest = self.cancelled = 0
        self.last_tick = None
        self.process = None
        self.worker = threading.Thread(
            target=self.run, name="voice-capture", daemon=True
        )

    def onset(self, number):
        with self.lock:
            if self.stop.is_set():
                return
            self.latest = number
            self.last_tick = None
            # Empty draft only. Interrupt directly, without waiting for the UI,
            # the ASR worker or a response from the remote model.
            self.interrupt()
            self.events.put(("speech", number, ""))

    def countdown(self, number, seconds):
        tenth = round(seconds * 10)
        if tenth != self.last_tick:
            self.last_tick = tenth
            status = (
                f"Pausa · {tenth / 10:.1f} s".replace(".", ",")
                if tenth
                else "Transcribiendo…"
            )
            self.events.put(("pause", number, status))

    def cancel(self):
        with self.lock:
            self.cancelled = self.latest

    def dispatch(self, number, send):
        with self.lock:
            if self.stop.is_set() or number != self.latest or number <= self.cancelled:
                return False
            self.cancelled = number
            send()
            return True

    def attach(self, proc):
        with self.lock:
            self.process = proc
            if self.stop.is_set():
                proc.kill()

    def close(self):
        with self.lock:
            self.stop.set()
            if self.process and self.process.poll() is None:
                self.process.kill()

    def decode(self, source, asr, fragments):
        import numpy as np

        previous = 0
        while not self.stop.is_set():
            try:
                clip = self.clips.get(timeout=0.1)
            except queue.Empty:
                continue
            n = clip.segment
            if previous <= self.cancelled:
                fragments.finish()
            previous = n
            if n <= self.cancelled:
                continue
            if isinstance(clip, source.TurnEnd):
                text = fragments.finish()
                if n == self.latest and n > self.cancelled:
                    self.events.put(("final", n, text))
                continue
            if clip.reason == "partial" and n != self.latest:
                continue
            samples = np.frombuffer(clip.pcm, dtype="<i2").astype(np.float32) / 32768
            text = " ".join(asr.decode(samples).split())
            draft = fragments.add(clip.reason, text if text.isprintable() else "")
            if n == self.latest and n > self.cancelled and draft:
                self.events.put(("preview", n, draft))

    def run(self):
        decoder = asr = None
        error = "No pude cargar AirStick Preview"
        try:
            source, fragments = load_audio(self.source)
            api = source.preview()
            error = "No pude iniciar el reconocimiento local"
            asr = source.recognizer(api, self.attach, self.stop.is_set)
            if self.stop.is_set():
                return

            def process():
                try:
                    self.decode(source, asr, fragments())
                except Exception:  # noqa: BLE001 - never log audio or transcripts
                    if not self.stop.is_set():
                        self.events.put(("error", 0, "Falló el reconocimiento local"))
                        self.stop.set()

            decoder = threading.Thread(target=process, name="voice-asr", daemon=True)
            decoder.start()
            stream = source.Input(
                api, self.onset, self.clips.put_nowait, self.countdown
            )
            error = "Micrófono ocupado o sin señal de PipeWire"
            source.capture(
                api, stream, self.stop, lambda: self.events.put(("ready", 0, ""))
            )
        except Exception:  # noqa: BLE001 - no private exception text in UI or logs
            if not self.stop.is_set():
                self.events.put(("error", 0, error))
        finally:
            self.close()
            if decoder:
                decoder.join()
            if asr:
                asr.close()
