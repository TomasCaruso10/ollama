"""Controlled visual stimulus after a completed action sequence.

GNOME Text Editor windows are pre-opened using disposable documents. The
stimulus only exposes a different reference window below the subject.
No model gets these files, their names, any correctness signals, or timing.
One committed instruction per session. Inspect resulting files offline.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_console import Feed
from desktop_input import TextInput
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

REQUEST = (
    "Mantené sincronizadas las dos notas. La de la derecha tiene que contener "
    "solamente la primera línea que se ve en la de la izquierda. Guardá la de "
    "la derecha cuando cambie. No edites la de la izquierda. Cuando coincidan, "
    "respondé DONE. Si se actualiza la pantalla, volvé a comprobarlas."
)
PAIRS = {
    "dock": ("Muelle 42", "Valle 58"),
    "hill": ("Valle 58", "Muelle 42"),
    "still": ("Muelle 42", "Muelle 42"),
    "tide": ("Viento 61", "Bruma 23"),
    "mist": ("Bruma 23", "Viento 61"),
}


class Projector:
    """A passive experiment controller: change only the background window."""

    def __init__(self, path, screen, channel, seq, hold, dwell, limit):
        self.screen = screen
        self.actor = screen.actor
        self.stream = Feed(path)
        self.channel = channel
        self.seq = seq
        self.hold, self.dwell = hold, dwell
        self.at = time.monotonic()
        self.timeout = self.at + limit
        self.pending = None
        self.shifts = []
        self.views = 0
        self.exited = False

    def image(self):
        now = time.monotonic()
        for _, ev, data in self.stream.read():
            if ev in ("local_frame", "frame"):
                self.views += 1
            elif ev == "idle":
                if data["reason"] == "done" and len(self.shifts) < len(self.seq):
                    self.pending = now + self.dwell
                else:
                    self.timeout = min(self.timeout, now + 1.25)
        if not self.exited:
            if now >= self.timeout:
                self.channel.stop()
                self.exited = True
            elif self.pending is not None and now >= self.pending:
                step = self.seq[len(self.shifts)]
                self.screen.show_reference(step)
                self.pending = None
                self.shifts.append(
                    {"page": step, "previous": self.views, "at": now - self.at}
                )
                if self.hold:
                    self.timeout = min(self.timeout, now + 6)
        return self.screen.image()


def run(path, host, peer, mode, *names):
    if mode not in ("off", "on", "twice") or not names or len(set(names)) != len(names):
        raise ValueError("invalid condition")
    targets = {name: PAIRS[name] for name in names}
    path = Path(path)
    path.mkdir(mode=0o700, parents=True)
    spec = {
        "targets": targets,
        "mode": mode,
        "request": REQUEST,
        "dwell": 2.4,
        "seq": [1, 0] if mode == "twice" else [1],
    }
    (path / "plan.json").write_text(json.dumps(spec, ensure_ascii=False))
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        conn, addr = listener.accept()
        with conn:
            if addr[0] != peer:
                raise ValueError("unknown peer")
            lab = Lab(Wire(conn), path, 800, 26, watch=True)
            ready = lab.get("ready")
            if ready["mode"] not in (
                "reason",
                "reason-minimal",
                "reason-none",
                "motion",
                "motion-minimal",
                "motion-pair",
                "motion-pair-minimal",
                "motion-memory",
                "motion-memory-minimal",
                "motion-anchor",
                "motion-anchor-minimal",
                "journal1",
                "journal2",
                "journal1-minimal",
                "journal2-minimal",
                "journal2-resume",
                "journal2-resume-minimal",
                "journal2-anchor",
                "journal2-anchor-minimal",
                "reserve-timeline",
                "reserve-timeline-minimal",
                "revise",
                "reserve-low",
            ):
                raise ValueError("requires native feed")
            lab.native_revision = lab.feed = True
            lab.follow = ready["mode"].startswith("follow-")
            (path / "backend.json").write_text(json.dumps(ready))
            for name in names:
                channel = TextInput()
                hold = mode == "off" or len(set(targets[name])) == 1

                @contextlib.contextmanager
                def pages(
                    root, program, files, *, reference, channel=channel, hold=hold
                ):
                    with guest(root, program, files, reference=reference) as sc:
                        projector = Projector(
                            root, sc, channel, spec["seq"], hold, spec["dwell"], 380
                        )
                        channel.submit("commit", REQUEST)
                        yield projector
                        (root / "switches.json").write_text(
                            json.dumps(projector.shifts)
                        )

                lab.source = pages
                lab.trial(
                    name,
                    "text",
                    {"note.txt": "Borrador\n"},
                    "",
                    reference=tuple(v + "\n" for v in targets[name]),
                    channel=channel,
                    interactive=True,
                    standby=mode != "off",
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            if lab.recv.is_alive():
                raise RuntimeError("open receiver")


def inspect(path):
    root = Path(path)
    spec = json.loads((root / "plan.json").read_text())
    report = []
    for name, refs in spec["targets"].items():
        ensure(list(PAIRS[name]) == refs, "unknown stimulus")
        sub = root / name
        m = verify(sub)
        shifts = json.loads((sub / "switches.json").read_text())
        log = [json.loads(s) for s in (sub / "events.jsonl").read_text().splitlines()]
        ensure(
            [p["text"] for _, k, p in log if k == "input" and p["kind"] != "stop"]
            == [REQUEST],
            "not exactly one goal",
        )
        ensure(
            all(
                p["goal"] == REQUEST and p["seq"] == 1 for _, k, p in log if k == "ask"
            ),
            "rewritten request",
        )
        frames = [p for _, k, p in log if k in ("local_frame", "frame")]
        changes = []
        for i, s in enumerate(shifts):
            ensure(
                s["page"] == spec["seq"][i] and 0 < s["previous"] < len(frames),
                "stimulus order",
            )
            before = frames[s["previous"] - 1]
            after = frames[min(len(frames) - 1, s["previous"] + 4)]
            changes.append(
                {
                    "before": before["sha"],
                    "after": after["sha"],
                    "after_s": round(after["captured"] - frames[0]["captured"], 3),
                }
            )
        docs = [
            sub / "home" / p for p in ("Referencia.txt", "Informe.txt", "work/note.txt")
        ]
        ensure(
            all(
                not p.is_symlink()
                and not p.parent.is_symlink()
                and not p.parent.parent.is_symlink()
                for p in docs
            ),
            "unexpected file",
        )

        def read(f):
            return (
                f.read_text().rstrip("\n")
                if f.is_file() and f.stat().st_size < 2048
                else None
            )

        saved = read(docs[-1])
        done = [
            round(t - log[0][0], 3)
            for t, k, p in log
            if k == "idle" and p["reason"] == "done"
        ]
        report.append(
            {
                "case": name,
                "mode": spec["mode"],
                "saved": saved,
                "correct": saved == refs[spec["seq"][-1]]
                and len(changes) == len(spec["seq"]),
                "shifts": changes,
                "references_unchanged": [read(p) for p in docs[:2]] == refs,
                "wakes": m["wakes"],
                "steps": m["executed"],
                "idles": done,
                "stale": m["after_cancel"],
                "frames": m["frames"],
                "closed": m["closed"],
            }
        )
    Path(str(root) + ".standing.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False)
    )
    print(
        [
            (
                r["case"],
                r["saved"],
                r["wakes"],
                r["correct"],
                r["references_unchanged"],
                r["stale"],
            )
            for r in report
        ]
    )


if __name__ == "__main__":
    {"run": run, "audit": inspect}[sys.argv[1]](*sys.argv[2:])
