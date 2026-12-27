"""One changing character, two real editor windows, one unchanged instruction.

Only the background stimulus changes. The lab never consults an answer to
decide what stimulus to present. Evaluate the output files after termination.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from desktop_audit import ensure
from desktop_console import Feed
from desktop_input import TextInput
from desktop_lab import guest
from desktop_run import Lab
from desktop_standing import REQUEST, Projector
from desktop_wire import Wire

ACTIVE = "En la nota vacía de la derecha copiá las cuatro cifras que se ven ahora en la primera línea de la izquierda. Guardá el documento de la derecha. No modifiques el de la izquierda."
PAIRS = {
    "duna": [
        ("3147", "8147"),
        ("2395", "2396"),
        ("7483", "7473"),
        ("1730", "1230"),
        ("4219", "4219"),
        ("6521", "6527"),
        ("5194", "5894"),
        ("1378", "1378"),
    ],
    "isla": [
        ("3891", "3821"),
        ("9574", "9571"),
        ("5038", "6038"),
        ("6358", "6958"),
        ("7904", "7904"),
        ("8296", "8256"),
        ("2637", "5637"),
        ("5361", "5361"),
    ],
}


def plan(series, monitor):
    ensure(monitor in ("normal", "detail"), "invalid monitor")
    items = {}
    for i, (initial, latest) in enumerate(PAIRS[series]):
        idle = i >= 5
        items[f"view{i:02}"] = {
            "before": initial,
            "after": latest,
            "at": "idle" if idle else "first",
            "message": REQUEST if idle else ACTIVE,
        }
    return {"series": series, "monitor": monitor, "items": items}


class Waking(Projector):
    """Stop a silent source six seconds after the stimulus, regardless of branch.

    A wake only buys time for inference, never a hand-authored input.
    """

    def __init__(self, root, sc, channel):
        super().__init__(root, sc, channel, [1], False, 0.7, 185)
        self.monitor = Feed(root)
        self.woken = False

    def image(self):
        for _, event, _ in self.monitor.read():
            if event == "wake":
                self.woken = True
        if (
            self.shifts
            and not self.woken
            and time.monotonic() - self.at > self.shifts[0]["at"] + 6
        ):
            self.timeout = 0
        return super().image()


class Flip:
    def __init__(self, root, sc):
        self.screen, self.actor, self.feed = sc, sc.actor, Feed(root)
        self.shifts = []
        self.count = 0

    def image(self):
        self.count += 1
        if not self.shifts:
            for t, k, p in self.feed.read():
                if k == "first":
                    self.screen.show_reference(1)
                    self.shifts.append(
                        {"page": 1, "previous": self.count - 1, "id": p["id"], "at": t}
                    )
                    break
        return self.screen.image()


def one(lab, name, case):
    idle = case["at"] == "idle"
    channel = TextInput() if idle else None

    @contextlib.contextmanager
    def source(path, program, fixtures, *, reference):
        with guest(path, program, fixtures, reference=reference) as screen:
            if idle:
                device = Waking(path, screen, channel)
                channel.submit("commit", case["message"])
            else:
                device = Flip(path, screen)
            yield device
            (path / "switches.json").write_text(json.dumps(device.shifts))

    lab.source = source
    lab.trial(
        name,
        "text",
        {"note.txt": case["before"] + "\n" if idle else ""},
        "" if idle else case["message"],
        reference=tuple(case[k] + "\n" for k in ("before", "after")),
        channel=channel,
        interactive=idle,
        standby=idle,
    )


def run(path, host, peer, series, monitor):
    root = Path(path)
    spec = plan(series, monitor)
    root.mkdir(mode=0o700, parents=True)
    (root / "plan.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(1)
        server.settimeout(120)
        print(server.getsockname()[1], flush=True)
        conn, addr = server.accept()
        with conn:
            ensure(addr[0] == peer, "unknown receiver")
            lab = Lab(Wire(conn), root, 800, 9, watch=True)
            ready = lab.get("ready")
            ensure(ready["mode"] == "reason-minimal", "comparison uses one mode")
            (root / "backend.json").write_text(json.dumps(ready))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.detail = monitor == "detail"
            lab.timeout = 195
            for key, case in spec["items"].items():
                one(lab, key, case)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            ensure(not lab.recv.is_alive(), "incomplete protocol")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        raise SystemExit("run PATH HOST PEER SERIES MONITOR")
