"""Physical-action-free transport soak in a private, in-process TCP pair.

No model, real desktop, GPU, application or X connection. Only WAIT records.
Tests flow control, simultaneous corrections and acknowledgement of cancelled
work. An observer must not count these records as inference or task success.
"""

import contextlib
import io
import itertools
import json
import socket
import statistics
import sys
import threading
import time
from collections import Counter
from pathlib import Path

from PIL import Image

from desktop_audit import ensure, verify
from desktop_baton import Baton, Portable, evidence
from desktop_input import TextInput
from desktop_node import Inbox
from desktop_run import Lab
from desktop_wire import Wire


class Jitter(Wire):
    """Hold up the remote read, NOT the writer or the capture thread."""

    def __init__(self, peer):
        super().__init__(peer)
        self.holds = []

    def events(self):
        for event in super().events():
            if event["event"] == "frame" and event["idx"] % 73 == 8:
                delay = (2.45, 0.44, 1.22, 3.05, 1.60)[len(self.holds) % 5]
                self.holds.append([event["idx"], delay])
                time.sleep(delay)
            yield event


class Consumer:
    """Exercise the latest-only channel. Never produces mouse or keyboard events."""

    def run(self, q, jpeg, live, progress, *, prior_views):
        progress({"backlog": True})
        # Ignore cancellation until the simulated service time ends.
        time.sleep((0.16, 1.93, 0.21, 0.56, 0.87, 0.49, 0.11)[q["id"] % 7])
        return {"reason": "stop", "text": "WAIT"}


class Screen:
    class EmptyDisplay:
        def sync(self):
            pass

    d = EmptyDisplay()

    def __init__(self, channel, duration):
        self.channel = channel
        self.duration = duration
        self.start = None
        self.next = 1.8
        self.index = 0
        self.sequence = []
        self.views = [
            Image.new("RGB", (160, 120), color)
            for color in ("#242867", "#756132", "#384340")
        ]

    def image(self):
        now = time.monotonic()
        if self.start is None:
            self.start = now
        dt = now - self.start
        if dt >= self.duration:
            self.channel.stop()
        elif dt >= self.next:
            if self.index % 2 == 0:
                self.channel.submit("draft", "v")
                self.next += 0.18
            else:
                # Repeated A-B-A content must get separate grants.
                self.channel.submit("commit", "AB"[self.index // 2 % 2])
                self.next += (4.7, 6.3, 7.9)[(self.index // 2) % 3]
            self.index += 1
        return self.views[int((dt + 1) / 4.72) % len(self.views)]


def measure(path):
    check = verify(path)
    rows = [json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()]
    extra = evidence(rows, "anchor")
    ensure(
        check["after_cancel"] == 0
        and not check["physical_events"]
        and not check["characters_sent"]
        and set(check["executed"]) <= {"WAIT"},
        "unexpected transport effect",
    )
    frames = [p["captured"] for t, k, p in rows if k in ("frame", "local_frame")]
    gaps = [b - a for a, b in itertools.pairwise(frames)]
    triggers = Counter(p["reason"] for t, k, p in rows if k == "revision")
    times = {p["id"]: t for t, k, p in rows if k == "revision"}
    discard = [t - times[p["id"]] for t, k, p in rows if k == "discard"]
    stallpoints = [t for t, k, p in rows if k == "stalled"]
    restored = [t for t, k, p in rows if k == "resumed"]
    ensure(0 <= len(stallpoints) - len(restored) <= 1, "unpaired signal cuts")
    back = [b - a for a, b in zip(stallpoints, restored)]
    ensure(all(t >= 0 for t in back), "impossible resume")
    live = len(
        [1 for _, event, p in rows if event == "input" and p["kind"] == "commit"]
    )
    return {
        **{
            k: check[k]
            for k in (
                "after_cancel",
                "frames",
                "local_only",
                "cancelled",
                "queries",
                "physical_events",
                "closed",
            )
        },
        **extra,
        "seconds": round(frames[-1] - frames[0], 3),
        "p50_frame_ms": round(statistics.median(gaps) * 1000, 2),
        "max_gap_ms": round(max(gaps) * 1000, 2),
        "stalled": len(stallpoints),
        "resumed": len(restored),
        "edits": live,
        "triggers": dict(triggers),
        "max_discard_ms": round(max(discard, default=0) * 1000, 2),
        "scope": "loopback WAIT only; not inference",
    }


def run(path, duration="28"):
    duration = float(duration)
    ensure(10 <= duration <= 825, "test length must fit the panel lifetime")
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    control = TextInput()
    control.submit("commit", "A")
    screen = Screen(control, duration)

    @contextlib.contextmanager
    def source(path, program, fixtures):
        path.mkdir(mode=0o700)
        yield screen

    with contextlib.ExitStack() as stack:
        listener = stack.enter_context(socket.socket())
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        peer = stack.enter_context(socket.create_connection(listener.getsockname()))
        local = stack.enter_context(listener.accept()[0])
        delayed = Jitter(peer)
        backend = Portable(Baton("anchor"), Consumer())
        receiver = Inbox(delayed, backend)
        capture = Lab(Wire(local), path, 160, 4096, source=source, watch=True)
        capture.receipts = True
        capture.follow = False
        thread = threading.Thread(target=receiver.serve, daemon=True)
        thread.start()
        with contextlib.redirect_stdout(io.StringIO()):
            capture.trial(
                "transport", "empty", {}, "", channel=control, interactive=True
            )
        capture.out.send("end")
        capture.get("bye")
        capture.out.close()
        thread.join(6)
        peer.close()
        capture.recv.join(4)
        ensure(
            not thread.is_alive() and not capture.recv.is_alive(),
            "open background stream",
        )
    summary = measure(path / "transport")
    (path / "probe.json").write_text(
        json.dumps({"holds": delayed.holds, "summary": summary}, indent=2) + "\n"
    )
    print(summary)
    ensure(
        summary["stalled"] >= 1
        and summary["resumed"] >= 1
        and summary["cancelled"] >= 1
        and summary["local_only"] > 0,
        "no adverse traffic",
    )


if __name__ == "__main__":
    run(*sys.argv[1:])
