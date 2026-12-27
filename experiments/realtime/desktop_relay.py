"""Change the model on an interrupt, not only at an action boundary.

One user-selected adapter per committed *request* that reaches inference.
A repeated (screen-driven) query is not a new request. Selection ignores
goal contents, predictions and application state. MLX stays connected to
the entire local video stream. HTTP adapters see only the requested JPEG,
the new goal and physically delivered input history. There is no transfer
of model caches, hidden reasoning, or unfinished proposals.
"""

import base64
import contextlib
import copy
import http.client
import json
import queue
import socket
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bench import OUT, ask, power, server
from desktop_chat import OllamaChat
from desktop_compatible import Compatible
from desktop_handoff import FreshReference, public
from desktop_reactive import Bridge, Work, now
from desktop_session import VisualSession
from desktop_wire import Wire
from direct import runnerport


class Route:
    def __init__(self, plan):
        if not 1 <= len(plan) <= 64 or any(
            x not in {"mlx", "chat", "sse", "reference"} for x in plan
        ):
            raise ValueError("invalid route")
        self.plan = tuple(plan)
        self.clear()

    def clear(self):
        self.count = 0
        self.seq = 0
        self.goal = None

    def choose(self, q):
        seq = q["seq"]
        if type(seq) is not int or seq < 1 or seq < self.seq:
            raise ValueError("old goal")
        if self.seq != seq:
            self.seq = seq
            self.goal = q["goal"]
            self.count += 1
        elif self.goal != q["goal"]:
            raise ValueError("request mutated without an interrupt")
        return self.plan[min(self.count, len(self.plan)) - 1]


class Local(dict):
    """Not serializable into this type by the wire's JSON decoder."""


class FanIn:
    """Feed the owner loop without waiting for the next camera update."""

    def __init__(self, stream):
        self.stream = stream
        self.buf = queue.Queue(96)
        self.ended = threading.Event()
        self.reader = threading.Thread(target=self.pump, daemon=True)

    def post(self, p):
        if not self.ended.is_set():
            try:
                self.buf.put(p, timeout=5)
            except queue.Full:
                self.ended.set()

    def send(self, *a, **kw):
        self.stream.send(*a, **kw)

    def pump(self):
        try:
            for row in self.stream.events():
                if self.ended.is_set():
                    return
                self.post(row)
                if row.get("event") == "end":
                    return
            self.post(EOFError("relay lost peer"))
        except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:
            self.post(e)

    def events(self):
        self.reader.start()
        while not self.ended.is_set():
            try:
                p = self.buf.get(timeout=2)
            except queue.Empty:
                continue
            if isinstance(p, Exception):
                raise p
            yield p
            if p["event"] == "end":
                return
        raise BufferError("relay full")

    def close(self):
        self.ended.set()
        if self.reader.is_alive():
            with contextlib.suppress(OSError):
                self.stream.sock.shutdown(socket.SHUT_RD)
            self.reader.join(2)


def outside(queue_, adapter, request, jpeg, sha, state, stop):
    key = request["id"]

    def live():
        return not stop.is_set()

    def progress(row):
        # No raw chunks or reasoning are sent to the camera, even on failure.
        if live():
            keep = {
                "eval_count",
                "prompt_eval_count",
                "eval_duration",
                "prompt_eval_duration",
                "delta",
            }
            item = {
                k: v for k, v in row.items() if k in keep and type(v) in (int, float)
            }
            queue_.post(Local(event="chunk", id=key, data=item))

    try:
        if not live():
            out = {"reason": "cancelled", "text": None}
        else:
            out = adapter.run(request, jpeg, live, progress)
        if state != public(request, sha):
            raise ValueError("altered state")
        if not live():
            out = {"reason": "cancelled", "text": None}
        queue_.post(
            Local(event="answer", id=key, reason=out["reason"], text=out["text"])
        )
    except (
        OSError,
        RuntimeError,
        ValueError,
        EOFError,
        TypeError,
        KeyError,
        http.client.HTTPException,
    ) as e:
        queue_.post(
            Local(event="answer", id=key, reason="error", text=type(e).__name__)
        )


class Relay(Bridge):
    def __init__(self, peer, link, adapters, plan):
        self.route = Route(plan)
        if set(plan) - {"mlx"} - adapters.keys():
            raise ValueError("missing local adapter")
        self.adapters = adapters
        # Bridge caps the number of jobs (including cancelled, unacknowledged
        # jobs). Only one HTTP decoder at a time may own a stateful adapter.
        self.executor = ThreadPoolExecutor(1, thread_name_prefix="relay")
        self.side = {}
        self.stamps = {}
        super().__init__(FanIn(peer), link, None, effort="low")

    def offer(self, p):
        # Keep revision and authority identical to the public adapter contract.
        # Image changes on this route use explicit cancellation and re-issue.
        if any(p.get(k) for k in ("draft", "parent", "turns", "reserved_idx")):
            raise ValueError("unsupported route semantics")
        key = p["id"]
        name = self.route.choose(p)
        if self.latest is None or key <= self.highest or self.latest[0] != p["idx"]:
            raise ValueError("stale input")
        if len(self.jobs) >= 32 or any(not j.cancelled for j in self.jobs.values()):
            raise ValueError("overlapping goal")
        sha = self.latest[1]
        state = public(p, sha)
        self.stamps[key] = {
            "provider": name,
            "envelope": state,
            "turn": self.route.count,
        }
        if name == "mlx":
            return super().offer(p)
        self.highest = key
        self.jobs[key] = Work(p, sha, "external")
        stop = self.side[key] = threading.Event()
        jpeg = base64.b64encode(self.codec.last).decode()
        self.executor.submit(
            outside,
            self.wire,
            self.adapters[name],
            copy.deepcopy(p),
            jpeg,
            sha,
            state,
            stop,
        )

    def complete(self, key, work, reason, text=None):
        stamp = self.stamps.pop(key)
        if public(work.q, work.sha) != stamp["envelope"]:
            raise ValueError("mutated input")
        for row in work.parts:
            row.update(stamp)
        # Preserve route evidence even if the provider never returned a token.
        work.route = stamp["provider"] + ":" + work.route
        self.side.pop(key, None)
        super().complete(key, work, reason, text)

    def desktop(self, p):
        if isinstance(p, Local):
            key = p["id"]
            if key not in self.side:
                raise ValueError("orphan progress")
            work = self.jobs[key]
            if p["event"] == "chunk":
                if work.cancelled:
                    return
                if not work.parts:
                    self.wire.send(
                        "first",
                        id=key,
                        idx=work.q["idx"],
                        elapsed=now() - work.start,
                        local=now(),
                    )
                if len(work.parts) >= 1024:
                    raise BufferError("excess progress")
                work.parts.append(dict(p["data"], ticket=key))
                self.sending = key
            elif p["event"] == "answer":
                if work.cancelled:
                    self.complete(key, work, "cancelled")
                elif p["reason"] == "stop" and not work.parts:
                    raise ValueError("no token receipt")
                else:
                    self.complete(key, work, p["reason"], p.get("text"))
            else:
                raise ValueError("unknown internal message")
            return
        if p["event"] == "cancel" and p["id"] in self.side:
            key = p["id"]
            self.jobs[key].cancelled = True
            self.side[key].set()
            if self.sending == key:
                self.sending = None
            self.wire.send("cancel_ack", id=key)
            return
        if p["event"] == "reset":
            if self.jobs or self.pending:
                raise ValueError("busy")
            for backend in self.adapters.values():
                if hasattr(backend, "reset_epoch"):
                    backend.reset_epoch()
            self.route.clear()
        return super().desktop(p)

    def close(self):
        self.wire.close()
        for stop in self.side.values():
            stop.set()
        self.executor.shutdown(wait=True, cancel_futures=True)

    def serve(self):
        try:
            super().serve()
        finally:
            self.close()


def run(host, port, binary, tag, route, reference=None):
    if "AC Power" not in power():
        raise RuntimeError("requires AC")
    plan = Route(route.split("-")).plan
    with contextlib.ExitStack() as stack:
        api = stack.enter_context(server(binary, tag, 32 << 20))
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        adapters = {
            "chat": OllamaChat(api, "low", ceiling=512),
            "sse": Compatible(api, effort="low", ceiling=512),
        }
        if "reference" in plan:
            adapters["reference"] = stack.enter_context(
                contextlib.closing(FreshReference(Path(reference).resolve()))
            )
        with socket.create_connection((host, int(port)), timeout=20) as sock:
            wire = Wire(sock)
            wire.send("ready", backend="local", binary=binary, mode="relay", plan=plan)
            link = VisualSession(runnerport(tag), endpoint="converse")
            Relay(wire, link, adapters, plan).serve()


if __name__ == "__main__":
    run(*sys.argv[1:])
