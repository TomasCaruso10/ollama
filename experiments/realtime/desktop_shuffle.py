"""Visual handoff challenge. Two independent throwaway editor screens.

The source changes once on the first provisional token, regardless of
content. Only the video and fixed user's question are transmitted. Neither
this source nor the evaluator issues synthetic keyboard/mouse commands.
"""

import contextlib
import json
import random
import socket
import sys
import time
from functools import partial
from pathlib import Path

from desktop_audit import verify
from desktop_lab import guest
from desktop_refresh import PROBE
from desktop_run import Lab
from desktop_wire import Wire


class Switch:
    def __init__(self, path, first, second, after=1):
        self.path = path
        self.after = after
        self.first = first
        self.second = second
        self.selected = first
        self.switched = None
        self.position = 0

    @property
    def actor(self):
        self.advance()
        return self.selected.actor

    def advance(self):
        if self.switched is None:
            with (self.path / "events.jsonl").open() as f:
                f.seek(self.position)
                for line in f.readlines():
                    _, event, data = json.loads(line)
                    if (event == "first" and self.after == 1) or (
                        event == "progress" and data["count"] == self.after
                    ):
                        self.selected = self.second
                        self.switched = time.monotonic()
                        break
                self.position = f.tell()

    def image(self):
        self.advance()
        return self.selected.image()


@contextlib.contextmanager
def views(path, program, fixtures, after_token=1):
    if program != "text":
        raise ValueError("only isolated editor screens")
    path.mkdir(mode=0o700)
    before, after = fixtures
    with (
        guest(path / "A", program, {"note.txt": before + "\n"}) as a,
        guest(path / "B", program, {"note.txt": after + "\n"}) as b,
    ):
        a.image().save(path / "initial.png")
        selected = Switch(path, a, b, after_token)
        yield selected
        selected.image().save(path / "final.png")
        (path / "stimulus.json").write_text(
            json.dumps(
                {"values": [before, after], "switched": selected.switched is not None}
            )
        )


def plan(seed, count):
    rng = random.Random(int(seed))
    values = rng.sample(range(1000, 10000), 2 * int(count))
    pairs = []
    for a, b in zip(values[::2], values[1::2], strict=True):
        a, b = str(a), str(b)
        pairs.extend([(a, b), (b, a), (b, b)])
    rng.shuffle(pairs)
    return pairs


def run(path, host, peer, seed, count, mode, after="1"):
    if mode not in ("watch", "hold"):
        raise ValueError("no policy")
    after = int(after)
    if after not in (1, 2, 3, 4):
        raise ValueError("bad trigger")
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    pairs = plan(seed, count)
    (path / "plan.json").write_text(
        json.dumps({"pairs": pairs, "mode": mode, "seed": seed, "after": after})
    )
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        sock, addr = listener.accept()
        with sock:
            if addr[0] != peer:
                raise ValueError("unrecognized peer")
            lab = Lab(
                Wire(sock),
                path,
                800,
                1,
                source=partial(views, after_token=after),
                watch=mode == "watch",
            )
            ready = lab.get("ready")
            lab.native_revision = ready["mode"].removeprefix("follow-") in (
                "revise",
                "reason",
                "reason-minimal",
                "reason-none",
            )
            lab.feed = True
            lab.follow = ready["mode"].startswith("follow-")
            (path / "backend.json").write_text(json.dumps(ready))
            for n, pair in enumerate(pairs):
                lab.trial(f"view{n:02}", "text", pair, PROBE["goal"])
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            if lab.recv.is_alive():
                raise RuntimeError("incomplete close")


def analyze(path):
    path = Path(path)
    spec = json.loads((path / "plan.json").read_text())
    pairs = spec["pairs"]
    if pairs != [list(t) for t in plan(spec["seed"], len(pairs) // 3)]:
        raise ValueError("stimulus drift")
    rows = []
    for j, (old, new) in enumerate(pairs):
        sub = path / f"view{j:02}"
        audit = verify(sub)
        truth = json.loads((sub / "stimulus.json").read_text())
        if not truth["switched"] or truth["values"] != [old, new]:
            raise ValueError("no handoff")
        log = [json.loads(l) for l in (sub / "events.jsonl").read_text().splitlines()]
        trigger = int(spec.get("after", 1))
        first = next(
            t
            for t, k, p in log
            if k == "first"
            and trigger == 1
            or k == "progress"
            and p["count"] == trigger
        )
        incoming = next((t for t, k, p in log if k == "frame" and t > first), None)
        action = next(
            (
                p["first_press"]
                for _, k, p in log
                if k == "executed" and p.get("first_press") is not None
            ),
            None,
        )
        changed = old != new
        expected = "TYPE " + new
        correct = audit["executed"] == [expected]
        rows.append(
            {
                "n": j,
                "trigger": trigger,
                "rechecked": [
                    p["steps"][0].get("provisional", 0)
                    for _, k, p in log
                    if k == "result" and p.get("steps") and p.get("route") == "revise"
                ],
                "receipts": [p.get("route") for _, k, p in log if k == "result"],
                "to_first_press_ms": round((action - first) * 1e3, 2)
                if action is not None
                else None,
                "changed": changed,
                "correct": correct,
                "applied_after": action is not None
                and incoming is not None
                and incoming < action,
                "revisions": audit["scene_revisions"],
                "age": audit["age_action"],
                "actual": audit["executed"],
                "expected": expected,
                "frames": audit["frames"],
                "engine": audit["engine"],
            }
        )
    for change in (False, True):
        group = [r for r in rows if r["changed"] == change]
        print(
            spec["mode"],
            "changed",
            change,
            len(group),
            "issued after switch",
            sum(r["applied_after"] for r in group),
            "correct",
            sum(r["correct"] for r in group),
            "revisions",
            sum(r["revisions"] for r in group),
        )
    return rows


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(*sys.argv[2:])
    elif sys.argv[1] == "analyze":
        for path in sys.argv[2:]:
            rows = analyze(path)
            Path(str(path) + ".switch.json").write_text(json.dumps(rows, indent=2))
