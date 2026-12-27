"""Measure starvation/alignment in a real guest with a blinking notification.

The left page alternates on an independent wall clock. It never handles
an action. The right page can be edited normally; the plan is not shared
with the decoder. No answer checking until the trial has ended.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_input import TextInput
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

FIRST = "NOTIFICACION\n\nPing 12345\nCambio de estado\n"
SECOND = "ACTUALIZANDO\n\nProcesando\nEspera 67890\n"
CASES = {
    "pulse": (0.46, 180, 0, "Cielo 14"),
    "flicker": (0.32, 180, 1, "Luz 36"),
    "dwell": (0.41, 4.4, 0, "Rivera 20"),
    "slow": (0.95, 7.3, 1, "Dique 68"),
}
GOAL = "Reemplazá todo el texto de la nota de la derecha por {} y guardala. No toques la otra ventana ni cierres ninguna."


class Blink:
    def __init__(self, sc, feed, period, span, seconds):
        self.sc = sc
        self.actor = sc.actor
        self.feed = feed
        self.span = span
        self.period = period
        self.limit = seconds
        self.changes = []
        self.start = time.monotonic()
        self.live = True
        self.lost = False

    def image(self):
        now = time.monotonic() - self.start
        if self.live and now >= self.limit:
            self.live = False
            self.feed.stop()
        if (
            self.live
            and now <= self.span
            and now >= self.period * (1 + len(self.changes))
        ):
            # Only move the background page, never switch an active app back,
            # create a missing window or restore a changed document.
            from Xlib.error import BadWindow

            try:
                page = 1 - len(self.changes) % 2
                self.sc.target.get_geometry()
                self.sc.show_reference(page)
                self.changes.append([now, page])
            except BadWindow:
                self.live = False
                self.lost = True
                self.feed.stop()
        return self.sc.image()


def run(path, host, peer, policy, seconds, *cases):
    ensure(
        policy in ("renew", "align", "cycle") and len(cases) == len(set(cases)) > 0,
        "bad setup",
    )
    seconds = int(seconds)
    ensure(20 <= seconds <= 160 and all(c in CASES for c in cases), "invalid case")
    root = Path(path)
    root.mkdir(mode=0o700, parents=True)
    plan = {"policy": policy, "seconds": seconds, "cases": {c: CASES[c] for c in cases}}
    (root / "plan.json").write_text(json.dumps(plan))
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        conn, addr = listener.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(conn), root, 800, 7, watch=True)
            ready = lab.get("ready")
            ensure(
                ready["mode"] in ("reason", "reason-minimal", "reason-none"),
                "native expected",
            )
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.cadence = policy == "align"
            lab.cycle = policy == "cycle"
            lab.timeout = seconds + 40
            (root / "backend.json").write_text(json.dumps(ready))
            for name in cases:
                feed = TextInput()
                period, span, reverse, text = CASES[name]
                focus = GOAL.format(text)

                @contextlib.contextmanager
                def fixture(
                    p,
                    program,
                    files,
                    *,
                    reference,
                    feed=feed,
                    period=period,
                    span=span,
                    focus=focus,
                ):
                    with guest(p, program, files, reference=reference) as sc:
                        scene = Blink(sc, feed, period, span, seconds)
                        feed.submit("commit", focus)
                        yield scene
                        (p / "shifts.json").write_text(
                            json.dumps({"lost": scene.lost, "schedule": scene.changes})
                        )

                lab.source = fixture
                ref = (SECOND, FIRST) if reverse else (FIRST, SECOND)
                lab.trial(
                    name,
                    "text",
                    {"note.txt": "Borrador\n"},
                    focus,
                    reference=ref,
                    channel=feed,
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            ensure(not lab.recv.is_alive(), "receiver still open")


def audit(path):
    from desktop_scene import delta, pixels

    root = Path(path)
    config = json.loads((root / "plan.json").read_text())
    answers = []
    for case, cfg in config["cases"].items():
        folder = root / case
        m = verify(folder)
        ensure(list(CASES[case]) == cfg, "plan mismatch")
        shifts = json.loads((folder / "shifts.json").read_text())
        phases = shifts["schedule"]
        ensure(
            all(
                v[1] == 1 - i % 2 and v[0] + 0.01 >= (i + 1) * cfg[0]
                for i, v in enumerate(phases)
            ),
            "stimulus changed",
        )
        frames = {}
        proposals = {}
        commands = []
        targets = {}
        waits = []
        diffs = []
        old = 0
        for t, k, p in map(
            json.loads, (folder / "events.jsonl").read_text().splitlines()
        ):
            if k == "ask":
                targets[p["id"]] = p["idx"]
                ensure(p["goal"] == GOAL.format(cfg[3]), "changed request")
            if k == "frame":
                frames[p["idx"]] = (p["sha"], p["captured"])
            if k == "result":
                proposals[p["id"]] = p
            if k == "execute":
                q = proposals[p["id"]]
                idx = targets[p["id"]]
                src, end = frames[idx], frames[q["check_frame"]]
                ensure(
                    src[0] == q["sha"] and end[1] >= q["rx"] and t >= end[1],
                    "not fresh",
                )

                def image(pair, root=folder):
                    return pixels((root / (pair[0] + ".jpg")).read_bytes())

                before = image(src)
                count = delta(before, image(end))
                limit = max(24, round(before.width * before.height * 0.00015))
                ensure(count < limit, "actuated on wrong view")
                diffs.append(count)
                commands.append(q["text"])
                span = range(q["wait_frame"] + 1, q["check_frame"])
                lag = 0
                for i in span:
                    lag += int(delta(before, image(frames[i])) >= limit)
                old += lag
                waits.append(round(1000 * (t - q["rx"])))
        home = folder / "home"

        def text(file):
            if file.is_file() and not file.is_symlink() and file.stat().st_size < 2048:
                return file.read_text()
            return None

        a, b = (SECOND, FIRST) if cfg[2] else (FIRST, SECOND)
        intact = text(home / "Referencia.txt") == a and text(home / "Informe.txt") == b
        saved = text(home / "work" / "note.txt") in (cfg[3], cfg[3] + "\n")
        answers.append(
            {
                "case": case,
                "saved": saved,
                "intact": intact,
                "lost": shifts["lost"],
                "requirement": saved and intact and not shifts["lost"],
                "changes": len(phases),
                "revoked": m["scene_revisions"],
                "frames": m["frames"],
                "queries": m["queries"],
                "executed": commands,
                "waiting_ms": waits,
                "held_away": old,
                "pixel_delta": diffs,
                "closed": m["closed"],
                "stale": m["after_cancel"],
            }
        )
    Path(str(root) + ".blink.json").write_text(json.dumps(answers, indent=2))
    return answers


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        print(json.dumps(audit(sys.argv[2])))
