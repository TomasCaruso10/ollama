"""Transport independent of the chosen model. Single peer on a private link."""

import base64
import hashlib
import json
import queue
import socket
import threading
import zlib


class Wire:
    def __init__(self, sock):
        self.sock = sock
        self.lock = threading.Lock()
        self.sock.settimeout(90)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def send(self, event, **data):
        line = (
            json.dumps(
                dict(event=event, **data), ensure_ascii=True, separators=(",", ":")
            ).encode()
            + b"\n"
        )
        if len(line) > 2**21:
            raise ValueError("packet too large")
        with self.lock:
            self.sock.sendall(line)

    def events(self):
        with self.sock.makefile("rb") as inp:
            while True:
                line = inp.readline(2**21 + 1)
                if not line:
                    return
                if len(line) > 2**21 or not line.endswith(b"\n"):
                    raise ValueError("invalid packet")
                yield json.loads(line)


class FrameCodec:
    """Bounded byte deltas against the previous JPEG, not synthetic frames."""

    def __init__(self):
        self.last = None

    def pack(self, data):
        if len(data) > 1024 * 1024:
            raise ValueError("frame too large")
        if self.last == data:
            return {}
        # zlib only sees 32k of dictionary. Trim identical outer bytes first.
        raw = data
        head = tail = 0
        if self.last:
            n = min(len(data), len(self.last))
            while (
                head + 256 <= n
                and data[head : head + 256] == self.last[head : head + 256]
            ):
                head += 256
            while (
                head + tail + 256 <= n
                and data[-tail - 256 : len(data) - tail]
                == self.last[-tail - 256 : len(self.last) - tail]
            ):
                tail += 256
            raw = data[head : len(data) - tail]
        delta = zlib.compress(raw, 1)
        self.last = data
        if len(delta) + 32 < len(data):
            return {"z": base64.b64encode(delta).decode(), "h": head, "t": tail}
        return {"jpeg": base64.b64encode(data).decode()}

    def unpack(self, p):
        if "jpeg" in p and "z" in p:
            raise ValueError("ambiguous payload")
        if "jpeg" in p:
            data = base64.b64decode(p["jpeg"], validate=True)
        elif "z" in p:
            a, b = p["h"], p["t"]
            old = self.last or b""
            if not 0 <= a <= len(old) or not 0 <= b <= len(old) - a:
                raise ValueError("invalid overlap")
            codec = zlib.decompressobj()
            raw = codec.decompress(
                base64.b64decode(p["z"], validate=True), 1024 * 1024 + 1
            )
            if not codec.eof or codec.unused_data or codec.unconsumed_tail:
                raise ValueError("invalid compression")
            data = old[:a] + raw + old[len(old) - b :]
        else:
            data = self.last
        if (
            not data
            or len(data) > 1024 * 1024
            or hashlib.sha256(data).hexdigest() != p["sha"]
        ):
            raise ValueError("unverified frame")
        self.last = data
        return data


class Outbox:
    """Sequential writes off the camera thread. Bound memory, fail on overload."""

    def __init__(self, wire, capacity=64):
        self.wire = wire
        self.q = queue.Queue(capacity)
        self.failed = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def send(self, *args, **kw):
        if self.failed:
            raise self.failed
        self.q.put_nowait((args, kw))

    def run(self):
        try:
            while (item := self.q.get()) is not None:
                args, kw = item
                self.wire.send(*args, **kw)
        except (ValueError, OSError) as e:
            self.failed = e

    def close(self):
        self.q.put(None, timeout=2)
        self.thread.join(4)
        if self.failed:
            raise self.failed
        if self.thread.is_alive():
            raise TimeoutError("outbox stuck")
