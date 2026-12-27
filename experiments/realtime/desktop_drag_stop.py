"""Observe an operator requesting a pause during a drag. No chosen coordinates.

The test driver consumes public event names only. It sends an initial intent,
then a withdrawal (empty draft), then a stop. A failure to start dragging
counts as not exercised. Only the post-run assessor sees the filesystem.
"""

import hashlib
import json
import socket
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from desktop_audit import ensure
from desktop_conversation import Speaker
from desktop_field import TASKS, freeze, plan
from desktop_input import TextInput
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

MODE = "journal2-anchor-minimal"
BINARY = "realtime24"
ORDERS = {
    "river": (100, 310, 20, 230, 160, 200),
    "hill": (200, 160, 310, 20, 230, 100),
    "grove": (230, 20, 100, 200, 310, 160),
}
PAUSE = 1.25


def design(series):
    return {
        "series": series,
        "source": freeze(series),
        "ms": list(ORDERS[series]),
        "task": TASKS["parcel"],
        "mode": MODE,
        "binary": BINARY,
        "settle": PAUSE,
        "deadline": 108,
        "budget": 8,
    }


def seal():
    data = [design(s) for s in ORDERS]
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


class GestureClutch(Speaker):
    """Like the operator in the conversation experiments, not a desktop actor."""

    def __init__(self, folder, channel, series, ms):
        super().__init__(folder, channel, [])
        ensure(ms in ORDERS[series], "unregistered delay")
        self.delay = ms
        self.plan = design(series)

    def drive(self):
        try:
            end = time.monotonic() + self.plan["deadline"]
            origin = None
            committed = False
            while time.monotonic() < end:
                for t, event, p in self.feed.read():
                    if event == "goal":
                        origin = p["monotonic_origin"]
                    if not committed and event == "frame":
                        ensure(origin is not None, "missing origin")
                        self.channel.submit("commit", self.plan["task"])
                        committed = True
                    if event == "end":
                        raise InterruptedError
                    if event == "idle" or (event == "execute" and p["op"] == "DRAG"):
                        due = (
                            origin
                            + t
                            + (self.delay / 1000 if event == "execute" else 0)
                        )
                        self.wait(max(0, due - time.monotonic()))
                        paused = self.channel.submit("draft", "")
                        self.trace.append(
                            [event, t, self.delay, paused.received - origin]
                        )
                        self.wait(PAUSE)
                        return
                self.wait(0.002)
            if not committed:
                raise TimeoutError("no camera")
            self.trace.append(["timeout", None, self.delay, None])
        except InterruptedError:
            pass
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            self.error = exc
        finally:
            self.channel.stop()


def sensor(channel, series, ms):
    @contextmanager
    def source(folder, program, files):
        with guest(folder, program, files) as screen:
            driver = GestureClutch(folder, channel, series, ms)
            driver.worker.start()
            try:
                yield screen
            finally:
                driver.finish()
                # No state from the X server is read until the trial is over.
                screen.actor.d.sync()
                cursor = screen.root.query_pointer()
                with (folder / "switches.json").open("x") as f:
                    json.dump(
                        {
                            "x": cursor.root_x,
                            "y": cursor.root_y,
                            "buttons": cursor.mask & 0x1F00,
                        },
                        f,
                    )

    return source


def run(dest, host, peer, series):
    spec = design(series)
    root = Path(dest)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as sock:
        sock.bind((host, 0))
        sock.listen(1)
        sock.settimeout(120)
        print(sock.getsockname()[1], flush=True)
        c, addr = sock.accept()
        with c:
            ensure(addr[0] == peer, "unexpected connection")
            lab = Lab(Wire(c), root, 800, spec["budget"], watch=True)
            ready = lab.get("ready")
            ensure(
                ready
                == {
                    "backend": "Inkling",
                    "event": "ready",
                    "mode": MODE,
                    "binary": BINARY,
                },
                "wrong source",
            )
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.native_revision = lab.feed = True
            lab.follow = False
            for ms in spec["ms"]:
                channel = TextInput()
                lab.source = sensor(channel, series, ms)
                program, fixtures, _ = plan(series)["parcel"]
                lab.trial(
                    "release" + str(ms),
                    program,
                    fixtures,
                    "",
                    channel=channel,
                    interactive=True,
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "unclosed observer")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(seal())
    else:
        run(*sys.argv[1:])
