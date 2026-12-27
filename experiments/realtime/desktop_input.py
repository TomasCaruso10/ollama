"""Monotonic input revisions for the local, disposable desktop.

The UI supplies entire drafts, not incremental character guesses. An edit
invalidates the previous grant immediately. Only committed text can drive
a model request. No semantic interpretation happens on this channel.
"""

import json
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Revision:
    seq: int
    kind: str
    text: str
    received: float


class Permit:
    """A revocable physical input lease, deliberately unaware of text meaning."""

    def __init__(self, channel, seq, connected):
        self.channel = channel
        self.seq = seq
        self.connected = connected
        self.first = self.last = None
        self.count = self.characters = 0

    def __call__(self):
        return self.connected() and self.channel.current(self.seq)

    def emit(self, fn):
        def send():
            t = time.monotonic()
            fn()
            if self.first is None:
                self.first = t
            self.last = t
            self.count += 1

        return self.channel.dispatch(self.seq, self.connected, send)

    def measurements(self, start):
        return {
            "seq": self.seq,
            "physical_events": self.count,
            "characters_sent": self.characters,
            "first_press": None if self.first is None else self.first - start,
            "last_press": None if self.last is None else self.last - start,
        }


class TextInput:
    def __init__(self):
        self._lock = threading.Lock()
        self._last = Revision(0, "draft", "", time.monotonic())
        self._changes = []
        self._closed = False

    def submit(self, kind, text=""):
        if (
            kind not in ("draft", "commit", "stop")
            or not isinstance(text, str)
            or len(text) > 2048
            or (kind == "commit" and not text.strip())
            or (kind == "stop" and text)
        ):
            raise ValueError("invalid revision")
        with self._lock:
            if self._closed:
                raise RuntimeError("channel closed")
            seq = self._last.seq + 1
            if len(self._changes) >= 256:
                self._closed = True
                raise BufferError("input overflow")
            self._last = Revision(seq, kind, text, time.monotonic())
            self._changes.append(self._last)
            if kind == "stop":
                self._closed = True
            return self._last

    def changes(self):
        with self._lock:
            updates, self._changes = self._changes, []
            return updates

    def stop(self):
        try:
            self.submit("stop")
        except RuntimeError:
            with self._lock:
                if not self._closed:
                    raise

    def current(self, seq):
        with self._lock:
            return (
                not self._closed
                and self._last.seq == seq
                and self._last.kind == "commit"
            )

    def dispatch(self, seq, connected, fn):
        # Linearize one event with edits. No inference, sleep, or waiting
        # for a remote response while holding this lock.
        with self._lock:
            if (
                self._closed
                or self._last.seq != seq
                or self._last.kind != "commit"
                or not connected()
            ):
                return False
            fn()
            return True

    def read(self, lines):
        try:
            for raw in lines:
                if len(raw) > 16000:
                    raise ValueError("line too long")
                obj = json.loads(raw)
                if not isinstance(obj, dict) or set(obj) - {"kind", "text"}:
                    raise ValueError("unexpected key")
                if self.submit(obj.get("kind"), obj.get("text", "")).kind == "stop":
                    return
        finally:
            self.stop()
