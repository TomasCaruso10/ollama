"""Session-scoped observation receipts; never modify a partly generated action.

This is the MLX loopback side only. The network inbox is provider-neutral.
The frame channel continues reading and writing while decode or X input runs.
"""

import base64
import hashlib
import http.client
import queue
import threading
from collections import deque

from desktop_session import Persistent, TextLead, VisualSession


class FrameLink(VisualSession):
    """Single serialized HTTP writer, one demultiplexer, bounded outstanding work."""

    def __init__(self, port):
        self.receiver = None
        self.frames = threading.Condition()
        self.waiting = {}
        self.recent = deque(maxlen=8)
        self.previous = None
        self.broken = None
        self.queue = queue.Queue(maxsize=136)
        self.last_id = 0
        self.frame_id = 0
        self.expected = None
        self.generating = None
        self.received = 0
        self.payloads = 0
        self.overlap = []
        super().__init__(port)
        self.receiver = threading.Thread(
            target=self.pump, name="mlx-records", daemon=True
        )
        self.receiver.start()

    def observe(self, idx, sha, raw):
        if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("invalid camera bytes")
        with self.lock:
            with self.frames:
                if self.broken:
                    raise OSError("feed failed") from self.broken
                if idx <= self.last_id or len(self.waiting) >= 32:
                    raise BufferError("invalid or blocked feed")
                self.last_id = idx
                self.waiting[idx] = sha
                self.recent.append((idx, sha))
                message = {"sha256": sha}
                if self.previous != sha:
                    message["jpeg"] = base64.b64encode(raw).decode()
                    self.payloads += 1
                self.previous = sha
            self.send("observe", frame=idx, payload=message)

    def send(self, op, **data):
        if op == "next":
            payload = data["payload"]
            media = payload.get("Media")
            if media:
                if len(media) != 1:
                    raise ValueError("one observed image per request")
                jpeg = base64.b64decode(media[0]["data"], validate=True)
                ref = (self.frame_id, hashlib.sha256(jpeg).hexdigest())
                if ref not in self.recent:
                    raise ValueError("observation no longer available")
                data["frame"] = self.frame_id
                data["payload"] = dict(payload, Media=[dict(media[0], data="")])
            self.expected = (data["id"], data.get("frame", 0))
        super().send(op, **data)

    def record(self, row):
        tag = row["event"]
        if tag == "observed":
            with self.frames:
                idx = row.get("frame")
                if (
                    not self.waiting
                    or next(iter(self.waiting)) != idx
                    or row.get("sha256") != self.waiting[idx]
                ):
                    raise ValueError("misattributed visual receipt")
                del self.waiting[idx]
                self.received += 1
                if self.generating:
                    self.overlap.append([self.generating, idx])
                self.frames.notify_all()
            return
        if tag in (
            "accepted",
            "discard",
            "step",
            "result",
            "error",
        ) and self.expected != (row["id"], row.get("frame", 0)):
            raise ValueError("reply used another observation")
        if tag == "step":
            self.generating = row["id"]
        else:
            self.generating = None
        self.queue.put_nowait(row)

    def pump(self):
        try:
            while True:
                ev = super().receive()
                self.record(ev)
                if ev["event"] == "bye":
                    return
        except (
            ValueError,
            EOFError,
            OSError,
            KeyError,
            AttributeError,
            RuntimeError,
            TypeError,
            http.client.HTTPException,
            queue.Full,
        ) as exc:
            with self.frames:
                self.broken = exc
                self.frames.notify_all()
            try:
                self.queue.put_nowait(None)
            except queue.Full:
                pass

    def receive(self):
        if self.receiver is None:
            return super().receive()
        item = self.queue.get(timeout=75)
        if item is None:
            raise EOFError("observation session failed") from self.broken
        return item

    def barrier(self):
        with self.frames:
            if not self.frames.wait_for(
                lambda: not self.waiting or self.broken, timeout=10
            ):
                raise TimeoutError("unconfirmed observations")
            if self.broken:
                raise OSError("feed failed") from self.broken
            stats = {
                "acks": self.received,
                "jpeg": self.payloads,
                "during": self.overlap,
            }
            self.received = self.payloads = 0
            self.overlap = []
            self.previous = None
            return stats

    def close(self, abort=False):
        try:
            if getattr(self, "broken", None):
                abort = True
            super().close(abort=abort)
        finally:
            if self.receiver is not None:
                self.receiver.join(5)
                if self.receiver.is_alive():
                    raise TimeoutError("frame reader did not exit")


class Feed(Persistent):
    def __init__(self, port, question):
        self.port = port
        self.question = question
        self.link = FrameLink(port)

    def observe(self, idx, sha, raw):
        self.link.observe(idx, sha, raw)

    def select(self, idx):
        # Only called by the one decoder before requesting the next token.
        self.link.frame_id = idx

    def frame_summary(self):
        return self.link.barrier()

    def run(self, q, jpeg, live, progress):
        self.select(q["idx"])
        return super().run(q, jpeg, live, progress)


class FeedLead(Feed, TextLead):
    """Text prefill with an observation bound only at the decode boundary."""
