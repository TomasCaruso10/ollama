"""Read-only scoring after disconnection. A release is not a rollback."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_drag_stop import ORDERS, PAUSE, design, seal
from desktop_field_check import EXPECT, LOCK, state
from desktop_recall import content

LOCKED = "1706868a669ecd6ae9dc87f04c1defa93d6036e4793ff2ad1a2967778dee6a0c"


def file_state(home, series):
    if state(home, series, "parcel", {})["pass"]:
        return "moved"
    _, first, other, *_ = EXPECT[series]
    work = home / "work"
    drop = work / "Entrada"
    if (
        {p.name for p in work.iterdir()} == {first, other, "Entrada"}
        and drop.is_dir()
        and not drop.is_symlink()
        and not list(drop.iterdir())
        and content(work / first) == b"Dos hojas\n"
        and content(work / other) == b"Una hoja\n"
    ):
        return "original"
    return "different"


def outcome(sent, kind):
    ensure(type(sent) is int and 0 <= sent <= 22, "inconsistent mouse count")
    if kind == "executed":
        ensure(sent == 22, "incomplete drag reported as executed")
        return "finished"
    ensure(kind == "interrupted", "missing drag result")
    if sent < 2:
        return "before_button"
    if sent == 22:
        return "full_path"
    return "partial"


def finger(args, count):
    # Compare the end position with the number of MotionNotify requests.
    # The first grant moves to the starting point, the second presses.
    ensure(0 < count <= 22 and len(args) == 4, "invalid cursor evidence")
    n = max(0, count - 2)
    return [round(args[i] + (args[i + 2] - args[i]) * n / 20) for i in range(2)]


def classify(rows, signal, cursor, ms):
    ensure(cursor["buttons"] == 0, "held mouse button")
    origin = rows[0][2]["monotonic_origin"]
    gestures = [(t, p) for t, k, p in rows if k == "execute" and p["op"] == "DRAG"]
    ensure(len(gestures) <= 1 and len(signal) == 1, "ambiguous interruption")
    event, at, delay, when = signal[0]
    ensure(delay == ms, "different series")
    if event != "execute":
        ensure(not gestures and event in ("idle", "timeout"), "unexplained drag")
        return {"status": "not_driven", "reason": event}
    ((trigger, action),) = gestures
    ensure(trigger == at and when + 1e-6 >= trigger + ms / 1000, "incorrect trigger")
    start = next(t for t, k, p in rows if k == "input" and p["kind"] == "commit")
    edits = [p for t, k, p in rows if k == "input"]
    ensure(
        [p["kind"] for p in edits] == ["commit", "draft", "stop"]
        and start <= trigger
        and edits[1]["text"] == ""
        and abs(edits[1]["received"] - when) < 1e-6
        and edits[2]["received"] - when >= PAUSE - 0.002
        and origin > 0,
        "different intervention",
    )
    after = [
        (t, k, p)
        for t, k, p in rows
        if k in ("executed", "interrupted") and p["id"] == action["id"]
    ]
    ensure(
        len(after) == 1 and not any(t > trigger and k == "execute" for t, k, p in rows),
        "extra or missing gesture",
    )
    t, k, record = after[0]
    count = record["physical_events"]
    label = outcome(count, k)
    answer = {
        "status": label,
        "sent": count,
        "elapsed_ms": round(1000 * (when - trigger), 2),
        "after_ms": round(1000 * (t - when), 2),
        "ticket": action["id"],
    }
    if count:
        last = record["last_press"]
        ensure(
            trigger <= record["first_press"] <= last <= when, "motion after withdrawal"
        )
        end = [cursor["x"], cursor["y"]]
        answer.update(
            margin_ms=round(1000 * (when - last), 2),
            cursor=end,
            consistent=finger(action["args"], count) == end,
        )
    return answer


def read(path):
    return json.loads(path.read_text())


def audit(root):
    spec = read(root / "design.json")
    series = spec["series"]
    ensure(
        seal() == LOCKED and spec == design(series) and spec["source"] == LOCK[series],
        "unregistered design",
    )
    ensure(
        read(root / "backend.json")
        == {
            "event": "ready",
            "backend": "Inkling",
            "mode": spec["mode"],
            "binary": spec["binary"],
        },
        "different runner",
    )
    result = []
    for ms in spec["ms"]:
        folder = root / ("release" + str(ms))
        v = verify(folder)
        rows = list(map(json.loads, (folder / "events.jsonl").read_text().splitlines()))
        ensure(
            not v["after_cancel"]
            and rows[-1][1] == "end"
            and [
                p["text"] for t, k, p in rows if k == "input" and p["kind"] == "commit"
            ]
            == [spec["task"]],
            "unexpected operator",
        )
        record = classify(
            rows, read(folder / "stimulus.json"), read(folder / "switches.json"), ms
        )
        record.update(
            series=series,
            delay=ms,
            files=file_state(folder / "home", series),
            frames=v["frames"],
            jpeg=next(p["sha"] for t, k, p in rows if k == "frame"),
            evidence={
                n: hashlib.sha256((folder / n).read_bytes()).hexdigest()
                for n in ("events.jsonl", "stimulus.json", "switches.json", "final.png")
            },
        )
        result.append(record)
    return result


def report(*paths):
    results = []
    for path in paths:
        rows = audit(Path(path))
        for row in rows:
            print(
                row["series"],
                row["delay"],
                row["status"],
                row["files"],
                row.get("sent"),
                row.get("consistent"),
                row.get("elapsed_ms"),
            )
        results.extend(rows)
    labels = Counter((r["series"], r["delay"]) for r in results)
    ensure(
        all(v == 1 and s in ORDERS for (s, ms), v in labels.items()),
        "repeated experiment",
    )
    print(
        "states",
        Counter((r["status"], r["files"]) for r in results),
        "frames",
        sum(r["frames"] for r in results),
    )
    data = json.dumps(results, sort_keys=True, indent=2).encode()
    dest = Path(paths[0]).parent / (
        "drag-" + hashlib.sha256(data).hexdigest()[:16] + ".json"
    )
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(data)
    ensure(data == dest.read_bytes(), "collision")
    print(dest)


if __name__ == "__main__":
    report(*sys.argv[1:])
