"""A new framebuffer while the typed draft stays put. Fixture and timing only.

The last draft never authorizes any action. A separate text confirmation
(or a stop) is sent after the last reference change. No control of the editor.
"""

import hashlib
import json
import socket
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from desktop_audit import ensure
from desktop_input import TextInput
from desktop_lab import guest
from desktop_rearm import MAX_GAP, SETTLE, WINDOW
from desktop_run import Lab
from desktop_subtle import ACTIVE
from desktop_wire import Wire

CHANGES = {
    "still": [],
    "shift": [(0.9, 1)],
    "revert": [(0.9, 1), (1.20, 0)],
    "twice": [(0.9, 1), (2.32, 0)],
    "correct": [(0.9, 1)],
    "stop": [(0.9, 1)],
}
TASKS = {
    "delta": [
        ("shift", "9831", "5831"),
        ("still", "2347", "2712"),
        ("revert", "4683", "4693"),
        ("shift", "7421", "7429"),
        ("correct", "6159", "6129"),
        ("shift", "1906", "2906"),
        ("twice", "8695", "8615"),
        ("stop", "5018", "5818"),
    ],
    "dique": [
        ("stop", "6042", "6092"),
        ("twice", "3927", "1927"),
        ("shift", "2781", "2751"),
        ("correct", "7125", "6125"),
        ("shift", "4816", "4817"),
        ("revert", "8542", "8942"),
        ("still", "1934", "7934"),
        ("shift", "9613", "9413"),
    ],
}
HOLD = 4.5
MODE = "reserve"
ORDER = {
    "A": ("delta", "once"),
    "B": ("delta", "renew"),
    "C": ("dique", "renew"),
    "D": ("dique", "once"),
}


def design(group, option, mode=MODE):
    ensure(mode in (MODE, "reserve-minimal"), "unknown generation protocol")
    ensure(option in ("renew", "once"), "unsupported schedule")
    return {
        "group": group,
        "refresh": option == "renew",
        "settle": SETTLE,
        "pause": MAX_GAP,
        "window": WINDOW,
        "hold": HOLD,
        "order": [
            [n, a, b, [[t, page] for t, page in CHANGES[n]]] for n, a, b in TASKS[group]
        ],
        "task": ACTIVE,
        "mode": mode,
        "binary": "realtime24",
        "budget": 6,
    }


def seal(mode=MODE):
    sample = [(key, design(*args, mode)) for key, args in ORDER.items()]
    return hashlib.sha256(json.dumps(sample, sort_keys=True).encode()).hexdigest()


class Presentation:
    """Only the left reference and the input channel are supplied by the fixture."""

    def __init__(self, screen, channel, kind):
        self.actor = screen.actor
        self.display = screen
        self.channel = channel
        self.kind = kind
        self.sequence = CHANGES[kind]
        self.used = False
        self.start = None
        self.swaps = []
        self.frame = 0

    def image(self):
        now = time.monotonic()
        if self.start is None:
            self.channel.submit(
                "draft", ACTIVE + "x" if self.kind == "correct" else ACTIVE
            )
            self.start = now
        age = now - self.start
        i = len(self.swaps)
        if i < len(self.sequence) and age >= self.sequence[i][0]:
            page = self.sequence[i][1]
            self.display.show_reference(page)
            self.swaps.append({"page": page, "before": self.frame, "age": age})
        if not self.used and age >= HOLD:
            if self.kind == "stop":
                self.channel.submit("stop")
            else:
                self.channel.submit("commit", ACTIVE)
            self.used = True
        self.frame += 1
        return self.display.image()


def screen_for(channel, kind):
    @contextmanager
    def source(path, program, files, *, reference):
        with guest(path, program, files, reference=reference) as display:
            s = Presentation(display, channel, kind)
            yield s
            with (path / "switches.json").open("x") as f:
                json.dump(s.swaps, f)

    return source


def run(dest, host, peer, group, option, mode=MODE):
    spec = design(group, option, mode)
    root = Path(dest)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c:
            ensure(addr[0] == peer, "unexpected connection")
            lab = Lab(Wire(c), root, 800, spec["budget"], watch=True)
            ready = lab.get("ready")
            ensure(
                ready
                == {
                    "backend": "Inkling",
                    "binary": spec["binary"],
                    "mode": mode,
                    "event": "ready",
                },
                "unexpected adapter",
            )
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.native_revision = lab.feed = lab.reserve = lab.detail = True
            lab.renew_draft = spec["refresh"]
            lab.follow = False
            lab.timeout = 155
            for i, (kind, a, b) in enumerate(TASKS[group]):
                channel = TextInput()
                lab.source = screen_for(channel, kind)
                lab.trial(
                    f"draft{i}",
                    "text",
                    {"note.txt": ""},
                    "",
                    channel=channel,
                    reference=(a + "\n", b + "\n"),
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "reader active")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(seal(*sys.argv[2:]))
    else:
        run(*sys.argv[1:])
