"""Isolated edit-to-first-action measurements. Drills never specify any clicks.

This is a timing experiment, not the five-task success benchmark. One action
maximum; no actions at all on withdrawn drafts. All edits are snapshots.
"""

import json
import random
import socket
import statistics
import sys
import threading
import time
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_input import TextInput
from desktop_run import DEV, Lab
from desktop_wire import Wire

DELAY = {"submit": 1.70, "correct": 1.70, "late": 4.50, "withdraw": 3.20}


def steps(task, group):
    text = DEV[task][2]
    prefix = text[:8]
    final = text + "x" if group == "correct" else text
    enter = ("commit", text) if group != "withdraw" else ("stop", "")
    return [
        (0.0, "draft", prefix),
        (0.09, "draft", text[:16]),
        (0.21, "draft", final),
        (0.21 + DELAY[group], *enter),
    ]


def design():
    trials = [(name, group) for name in DEV if name != "revise" for group in DELAY]
    random.Random(2539).shuffle(trials)
    return trials


def type_schedule(channel, source, task, group, stop):
    deadline = time.monotonic() + 32
    while not source.is_file() or source.stat().st_size == 0:
        if stop.wait(0.02):
            return
        if time.monotonic() > deadline:
            channel.stop()
            return
    t = time.monotonic() + 0.33
    for dt, kind, text in steps(task, group):
        if stop.wait(max(0, t + dt - time.monotonic())):
            return
        channel.submit(kind, text)


def run(dest, host, peer):
    path = Path(dest)
    path.mkdir(parents=True, exist_ok=False)
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(110)
        print(s.getsockname()[1], flush=True)
        sock, addr = s.accept()
        with sock:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(sock), path, 800, 1, watch=True)
            ready = lab.get("ready")
            mode = ready["mode"]
            ensure(
                mode
                in (
                    "reserve",
                    "reserve-low",
                    "reserve-minimal",
                    "revise",
                    "reason",
                    "reason-minimal",
                ),
                "timing mode",
            )
            lab.follow = False
            lab.feed = lab.native_revision = True
            lab.reserve = mode.startswith("reserve")
            (path / "backend.json").write_text(json.dumps(ready))
            for task, group in design():
                name = task + "-" + group
                program, fixtures, _ = DEV[task]
                channel = TextInput()
                stop = threading.Event()
                worker = threading.Thread(
                    target=type_schedule,
                    args=(channel, path / name / "events.jsonl", task, group, stop),
                    daemon=True,
                )
                worker.start()
                try:
                    lab.trial(name, program, fixtures, "", channel=channel)
                finally:
                    stop.set()
                    worker.join(2)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(4)
            ensure(not lab.recv.is_alive(), "incomplete close")


def audit(path):
    rows = []
    for task, group in design():
        dest = Path(path) / (task + "-" + group)
        stats = verify(dest)
        log = [json.loads(x) for x in (dest / "events.jsonl").read_text().splitlines()]
        entered = [p for _, k, p in log if k == "input"]
        actual = [(item["kind"], item["text"]) for item in entered]
        schedule = steps(task, group)
        ensure(actual == [(kind, text) for _, kind, text in schedule], "missing edit")
        start = entered[-1]["received"]
        deviation = max(
            abs(e["received"] - entered[0]["received"] - delay)
            for e, (delay, _, _) in zip(entered, schedule, strict=True)
        )
        real = [
            p["first_press"]
            for _, k, p in log
            if k == "executed" and p["first_press"] is not None
        ]
        outputs = [
            p["text"] for _, k, p in log if k == "result" and p["reason"] == "stop"
        ]
        for t, k, _ in log:
            if k in ("ask", "execute", "first", "result", "progress"):
                ensure(group != "withdraw" and t >= start, "action before Enter")
        ensure(len(real) <= 1 and all(t >= start for t in real), "extra action")
        ensure(
            group not in ("withdraw", "correct") or stats["released"] == 0,
            "wrong promotion",
        )
        rows.append(
            dict(
                task=task,
                group=group,
                tail_ms=round(1000 * (real[0] - start), 2) if real else None,
                tap=outputs,
                timing=round(deviation * 1000, 2),
                **{
                    k: stats[k]
                    for k in (
                        "staged",
                        "retired",
                        "released",
                        "closed",
                        "physical_events",
                        "local_only",
                        "frames",
                    )
                },
            )
        )
    return rows


def compare(*paths):
    pairs = []
    for path in paths:
        rows = audit(path)
        Path(str(path) + ".edits.json").write_text(
            json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
        )
        print(
            "run", Path(path).name, "max deviation(ms)", max(r["timing"] for r in rows)
        )
        for group in DELAY:
            g = [r for r in rows if r["group"] == group]
            times = [r["tail_ms"] for r in g if r["tail_ms"] is not None]
            print(
                group,
                "n",
                len(times),
                "ms",
                statistics.median(times) if times else None,
                {
                    k: sum(r[k] for r in g)
                    for k in ("staged", "retired", "released", "physical_events")
                },
            )
        pairs.append(rows)
    if len(pairs) == 2:
        print(
            "same answers",
            sum(
                a["tap"] == b["tap"]
                for a, b in zip(*pairs, strict=True)
                if a["group"] != "withdraw"
            ),
        )


if __name__ == "__main__":
    {"run": run, "compare": compare}[sys.argv[1]](*sys.argv[2:])
