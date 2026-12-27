"""External one-key interference in an isolated guest. Never run on a user display.

The model is unchanged. The stimulus counts completed TYPE events, not
characters, positions, applications, answers or target values. It never
reads a document, adjusts focus, reverses anything or sends a correction.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from desktop_actions import Action, perform
from desktop_audit import ensure
from desktop_recovery import GOAL, HOLD, design
from desktop_run import Lab
from desktop_tandem import pair
from desktop_wire import Wire

MODE = "proof-journal2-anchor-minimal"


class Counter:
    def __init__(self):
        self.count = 0
        self.ticket = None

    def advance(self, kind, p):
        if kind == "execute":
            self.ticket = p["id"] if p["op"] == "TYPE" else None
        elif kind == "executed" and self.ticket is not None and p["id"] == self.ticket:
            self.ticket = None
            self.count += 1
            return self.count == 3
        elif kind == "interrupted":
            self.ticket = None
        return False


class Stimulus:
    def __init__(self, screen, path):
        self.display = screen
        self.path = path
        self.offset = 0
        self.counter = Counter()
        self.sent = False
        self.actor = screen.actor
        self.focus_policy = screen.focus_policy

    def image(self):
        if not self.sent:
            with (self.path / "events.jsonl").open("rb") as f:
                f.seek(self.offset)
                for line in f:
                    t, k, p = json.loads(line)
                    if self.counter.advance(k, p):
                        self.sent = True
                        # Separate from the agent's physical input connection.
                        start = time.monotonic()
                        ensure(
                            perform(self.display.screen, Action("TYPE", ("0",))),
                            "stimulus failed",
                        )
                        with (self.path / "stimulus.json").open("x") as log:
                            json.dump(
                                {
                                    "after": p["id"],
                                    "key": "0",
                                    "event_time": t,
                                    "elapsed": time.monotonic() - start,
                                },
                                log,
                            )
                        break
                self.offset = f.tell()
        return self.display.image()


@contextlib.contextmanager
def exposed(path, program, fixtures, *, reference):
    with pair(path, program, fixtures, reference=reference) as display:
        yield Stimulus(display, path)


def run(folder, host, peer, series, mode):
    ensure(
        series in ("pampa", "prado", *HOLD) and mode == MODE, "unplanned interference"
    )
    root = Path(folder)
    root.mkdir(mode=0o700, parents=True)
    plan = design(series)
    (root / "design.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    (root / "external.json").write_text(json.dumps({"key": "0", "after_type": 3}))
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        conn, addr = s.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(
                Wire(conn),
                root,
                plan["width"],
                plan["budget"],
                source=exposed,
                watch=True,
            )
            ready = lab.get("ready")
            ensure(
                ready
                == {
                    "backend": "Inkling",
                    "event": "ready",
                    "binary": "realtime25",
                    "mode": mode,
                },
                "wrong engine",
            )
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.follow = False
            lab.native_revision = lab.feed = lab.reflect = lab.orient = lab.reread = (
                True
            )
            lab.timeout = 540
            for side in plan["order"]:
                lab.trial(
                    "brief" + side,
                    "counter",
                    plan["files"],
                    GOAL,
                    reference=plan["fixtures"][side],
                    announce_focus=True,
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "open stream")


if __name__ == "__main__" and sys.argv[1] == "run":
    run(*sys.argv[2:])
