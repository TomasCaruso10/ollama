"""Test scene: a moving reference note with an independent single-digit update.

The isolated reference moves optically in two states. The evaluator never
controls the foreground, keyboard focus, inference, digits typed or timing.
"""

import contextlib
import hashlib
import io
import json
import socket
import sys
import time
from pathlib import Path

from desktop_audit import ensure
from desktop_input import TextInput
from desktop_lab import guest
from desktop_run import Lab
from desktop_subtle import ACTIVE, PAIRS
from desktop_wire import Wire

SAMPLES = {"mar": ("duna", (3, 4, 1, 0)), "sol": ("isla", (2, 0, 4, 3))}
PERIOD = 5
SWITCH = 44
DURATION = 130


def plan(key, mode):
    ensure(mode in ("cycle", "both", "stripe"), "unexpected policy")
    bank, indices = SAMPLES[key]
    items = {}
    for i in indices:
        a, b = PAIRS[bank][i]
        items[f"motion{i:02}"] = {"before": a, "after": b, "message": ACTIVE}
    return {
        "deck": key,
        "mode": mode,
        "cases": items,
        "period": PERIOD,
        "switch": SWITCH,
        "duration": DURATION,
    }


class Moving:
    def __init__(self, screen, channel):
        self.screen, self.actor, self.channel = screen, screen.actor, channel
        self.started = time.monotonic()
        self.tick = 0
        self.log = []
        self.lost = False
        self.stopped = False

    def image(self):
        from Xlib.error import BadWindow

        self.tick += 1
        t = time.monotonic() - self.started
        if t > DURATION and not self.stopped:
            self.channel.stop()
            self.stopped = True
        flip = self.tick == SWITCH
        if not self.stopped and (flip or (self.tick - 1) % PERIOD == 0):
            page = int(self.tick >= SWITCH)
            y = 16 * (((self.tick - 1) // PERIOD) % 2)
            try:
                # The reference is a pre-opened source; never restore a
                # missing window or direct an input into the foreground.
                self.screen.target.get_geometry()
                self.screen.pages[page].configure(y=y)
                if flip:
                    self.screen.show_reference(page)
                self.screen.d.sync()
                self.log.append([self.tick, page, y])
            except BadWindow:
                self.lost = self.stopped = True
                self.channel.stop()
        return self.screen.image()


def refs(row):
    return tuple(row[k] + "\n" for k in ("before", "after"))


def calibrate(base, key):
    base = Path(base)
    base.mkdir(mode=0o700)
    for name, row in plan(key, "both")["cases"].items():
        path = base / name
        with guest(path, "text", {"note.txt": ""}, reference=refs(row)) as sc:
            signal = Moving(sc, TextInput())
            data = []
            t = time.monotonic()
            for i in range(65):
                time.sleep(max(0, t + i / 10 - time.monotonic()))
                stream = io.BytesIO()
                signal.image().save(stream, "JPEG", quality=91)
                stamp = time.monotonic() - t
                raw = stream.getvalue()
                sha = hashlib.sha256(raw).hexdigest()
                data.append([stamp, sha])
                out = path / (sha + ".jpg")
                if not out.exists():
                    out.write_bytes(raw)
            (path / "sequence.json").write_text(
                json.dumps({"frames": data, "changes": signal.log, "lost": signal.lost})
            )
            print(key, name, len({q[1] for q in data}), signal.lost, flush=True)


def run(base, host, peer, key, mode):
    root = Path(base)
    spec = plan(key, mode)
    root.mkdir(mode=0o700)
    (root / "plan.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(1)
        server.settimeout(120)
        print(server.getsockname()[1], flush=True)
        conn, addr = server.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(conn), root, 800, 8, watch=True)
            ready = lab.get("ready")
            ensure(
                ready["mode"] == "reason-minimal" and ready["binary"] == "realtime23",
                "other mode",
            )
            (root / "backend.json").write_text(json.dumps(ready))
            lab.timeout = DURATION + 40
            lab.native_revision = lab.cycle = lab.feed = True
            lab.detail = mode in ("both", "stripe")
            lab.stripe = mode == "stripe"
            lab.follow = False
            for name, row in spec["cases"].items():
                channel = TextInput()

                @contextlib.contextmanager
                def fixture(
                    p,
                    program,
                    files,
                    *,
                    reference,
                    feed=channel,
                    message=row["message"],
                ):
                    with guest(p, program, files, reference=reference) as sc:
                        motion = Moving(sc, feed)
                        feed.submit("commit", message)
                        yield motion
                        (p / "shifts.json").write_text(
                            json.dumps(
                                {
                                    "changes": motion.log,
                                    "lost": motion.lost,
                                    "frames": motion.tick,
                                }
                            )
                        )

                lab.source = fixture
                lab.trial(
                    name,
                    "text",
                    {"note.txt": ""},
                    row["message"],
                    reference=refs(row),
                    channel=channel,
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            ensure(not lab.recv.is_alive(), "incomplete shutdown")


if __name__ == "__main__":
    {"calibrate": calibrate, "run": run}[sys.argv[1]](*sys.argv[2:])
