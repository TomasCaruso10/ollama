"""Persistent HTTP/1.1 link to the experimental loopback MLX scheduler.

Only a completed, still-current result can reach the actuator. One reader;
the caller receiving a revision may interrupt even before the first token.
"""

import http.client
import json
import threading
import time

from continuation import BOUNDARIES
from desktop_bind import Bind
from desktop_stream import read_steps
from direct import request
from incremental import incremental


class VisualSession:
    def __init__(
        self,
        port,
        timeout=60,
        *,
        endpoint="session",
        rewind=False,
        window=False,
        provider="inkling2",
    ):
        if provider not in ("inkling2", "terra") or (
            provider == "terra" and endpoint != "converse"
        ):
            raise ValueError("unsupported visual provider")
        self.provider = provider
        if window and (endpoint != "converse" or rewind):
            raise ValueError("incompatible observation window")
        if endpoint not in ("session", "converse"):
            raise ValueError("unsupported observation endpoint")
        self.lock = threading.Lock()
        self.conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
        self.response = None
        self.ticket = self.active = self.cancelled = 0
        self.ack_count = 0
        self.can_forget = False
        self.can_rewind = False
        self.can_window = False
        self.frame_cursor = self.job_cursor = 0
        self.nacks = set()
        try:
            self.conn.putrequest("POST", "/v1/vision/" + endpoint)
            self.conn.putheader("Content-Type", "application/x-ndjson")
            self.conn.putheader("Transfer-Encoding", "chunked")
            if rewind and endpoint == "converse":
                self.conn.putheader("X-Ollama-Visual-Rewind", "1")
            if window:
                self.conn.putheader("X-Ollama-Visual-Window", "1")
            self.conn.endheaders()
            # getresponse() may release the socket before a chunked request
            # is finished when the backend requests Connection: close.
            self.response = http.client.HTTPResponse(self.conn.sock)
            self.response.begin()
            if (
                self.response.status != 200
                or self.response.getheader("Content-Type") != "application/x-ndjson"
            ):
                raise RuntimeError(f"session status {self.response.status}")
            if self.receive() != {"event": "ready"}:
                raise ValueError("missing session greeting")
            self.can_forget = self.response.getheader("X-Ollama-Visual-Forget") == "1"
            if window:
                if (
                    not self.can_forget
                    or self.response.getheader("X-Ollama-Visual-Window") != "1"
                ):
                    raise RuntimeError("ordered window not negotiated")
                self.can_window = True
            self.can_rewind = bool(
                rewind
                and endpoint == "converse"
                and self.response.getheader("X-Ollama-Visual-Rewind") == "1"
            )
        except BaseException:
            self.close(abort=True)
            raise

    def send(self, op, **data):
        # Bind the selected provider at the wire boundary, not in the
        # historical prompt, dialogue or desktop decision code.
        if self.provider == "terra" and op in ("next", "stage", "commit"):
            turn = data["payload"]
            if turn.get("kind") != "inkling2" or turn.get("effort") not in (
                "none",
                "low",
            ):
                raise ValueError("expected a native visual turn")
            data["payload"] = turn | {
                "kind": "terra",
                "budget": min(192, turn["budget"]),
            }
        line = json.dumps(dict(op=op, **data), separators=(",", ":")).encode() + b"\n"
        if len(line) > 8 << 20:
            raise ValueError("oversized request")
        self.conn.send(b"%x\r\n" % len(line) + line + b"\r\n")
        if op == "observe":
            self.frame_cursor = data["frame"]
        elif op in ("next", "revise", "stage"):
            self.job_cursor = data["id"]

    def receive(self):
        while True:
            line = self.response.readline((1 << 20) + 1)
            if len(line) > 1 << 20 or not line.endswith(b"\n"):
                raise EOFError("truncated session")
            item = json.loads(line)
            if item["event"] != "cancel_ack":
                return item
            with self.lock:
                if item["id"] not in self.nacks:
                    raise ValueError("unexpected cancellation acknowledgement")
                self.nacks.remove(item["id"])
                self.ack_count += 1

    def interrupt(self):
        with self.lock:
            if self.active and self.active != self.cancelled:
                self.cancelled = self.active
                self.nacks.add(self.active)
                self.send("cancel", id=self.active)

    def exchange(self, payload, live, progress=None):
        with self.lock:
            if self.active:
                raise RuntimeError("decoder busy")
            if not live():
                return None
            self.ticket += 1
            self.active = ticket = self.ticket
            self.send("next", id=ticket, payload=payload)
        accepted = False
        rows = []
        try:
            while True:
                ev = self.receive()
                if ev.get("id") != ticket:
                    raise ValueError("wrong transaction")
                kind = ev["event"]
                if kind == "accepted" and not accepted:
                    accepted = True
                    continue
                if not accepted:
                    raise ValueError("transaction not admitted")
                if kind == "discard":
                    if live():
                        raise RuntimeError("unexpected discard")
                    return None
                if kind == "error":
                    raise RuntimeError(f"evaluation failed: {ev.get('status')}")
                if kind not in ("step", "result"):
                    raise ValueError("invalid transaction record")
                if len(rows) >= max(1, payload.get("stream_steps", 0)):
                    raise ValueError("too many steps")
                row = ev["body"]
                if payload.get("stream_steps") and bool(row["finish"]) != (
                    kind == "result"
                ):
                    raise ValueError("invalid commit")
                if progress and live():
                    progress(dict(row, ticket=ticket))
                rows.append(row)
                if kind == "result":
                    return rows if live() else None
                if not live():
                    self.interrupt()
        finally:
            with self.lock:
                self.active = 0

    def close(self, abort=False):
        try:
            if not abort:
                with self.lock:
                    if self.active:
                        raise RuntimeError("cannot close during decode")
                    self.send("end")
                    self.conn.send(b"0\r\n\r\n")
                if self.receive() != {"event": "bye"} or self.nacks:
                    raise ValueError("incomplete stream closure")
        finally:
            if self.response:
                self.response.close()
            self.conn.close()


class Persistent:
    def __init__(self, port, question):
        self.link = VisualSession(port)
        self.question = question
        self.port = port

    def interrupt(self):
        self.link.interrupt()

    def close(self):
        self.link.close()

    def decode(self, _conn, prompt, live, progress):
        limit = 40
        payload = dict(prompt, stream_steps=limit, stop=[*BOUNDARIES, "\n"])
        rows = self.link.exchange(payload, live, progress)
        if not rows:
            return {"reason": "cancelled", "text": None}
        return read_steps(
            (json.dumps(r) for r in rows), live, lambda row: None, limit, True
        )

    def run(self, q, jpeg, live, progress):
        payload = request([jpeg], self.question(q))
        del payload["Options"]
        return self.decode(None, payload, live, progress)


class PersistentBind(Persistent):
    def bind(self, q, jpeg, newer, live, progress):
        def prepare(port, payload):
            rows = self.link.exchange(payload, live)
            if not rows:
                raise InterruptedError("prefill cancelled")
            return dict(rows[0], ticket=self.link.ticket)

        try:
            return Bind(self.port, self.question, prepare, self.decode).bind(
                q, jpeg, newer, live, progress
            )
        except InterruptedError:
            if live():
                raise
            return {"reason": "cancelled", "text": None}


def lead_prefix(full):
    """Split at the *real* JPEG offset, not a literal image tag in the user's text."""
    first = full["Media"][0]
    pos = first["tag_offsets"][0]
    raw = full["Prompt"].encode()
    tag = f"[img-{first['id']}]".encode()
    if pos <= 0 or raw[pos : pos + len(tag)] != tag:
        raise ValueError("incorrect attachment offset")
    return {"prepare_only": True, "text_prefix": True, "Prompt": raw[:pos].decode()}


class TextLead(Persistent):
    """No stale image in the prefix. Bind only one frame after reading the goal."""

    def bind(self, q, jpeg, newer, live, progress):
        cancelled = {"reason": "cancelled", "text": None}
        prefix = lead_prefix(incremental([jpeg], self.question(q)))
        staged = self.link.exchange(prefix, live)
        if not staged or not live():
            return cancelled
        stats = staged[0]
        if (
            not stats.get("text_prefix")
            or {"token", "message", "text"}.intersection(stats)
            or not stats.get("tokens")
        ):
            raise ValueError("invalid text prefill")
        fresh = newer(time.monotonic(), dict(stats, ticket=self.link.ticket))
        if fresh is None or not live():
            return cancelled
        full = incremental([fresh], self.question(q))
        if lead_prefix(full) != prefix:
            raise ValueError("input changed while staging")
        return self.decode(None, full, live, progress)
