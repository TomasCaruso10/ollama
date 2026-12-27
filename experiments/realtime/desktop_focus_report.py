"""Post-termination comparison of the camera-only pointer-focus protocol."""

import json
import sys
from pathlib import Path
from statistics import median

from desktop_audit import ensure
from desktop_dayview import dataset, fingerprint
from desktop_deskday import design
from desktop_deskday_check import summarize
from desktop_epochs import inspect

PAIRS = (
    ("garden", "left", "A", "B2"),
    ("storm", "right", "D", "C"),
    ("coast", "right", "E", "F"),
)
PLAN_PREFIX = "xmasFocus"


def one(path, series, first, pointer):
    plan = design(series)
    spec = json.loads((path / "design.json").read_text())
    ensure(
        spec
        == {
            "plan": plan,
            "order": [first, "left" if first == "right" else "right"],
            "pointer": pointer,
        },
        "mixed conditions",
    )
    engine = json.loads((path / "backend.json").read_text())
    ensure(
        engine
        == {
            "mode": "reason-minimal",
            "event": "ready",
            "backend": "Inkling",
            "binary": "realtime22",
        },
        "model mismatch",
    )
    view = dataset(path)
    receipts = inspect(path)
    result = {}
    for run in view["runs"]:
        side = run["side"]
        root = path / side
        summary = summarize(root, plan)
        events = [
            json.loads(l) for l in (root / "events.jsonl").read_text().splitlines()
        ]
        asks = [p for _, k, p in events if k == "ask"]
        expected = "pointer" if pointer else None
        ensure(
            asks and all(q.get("focus") == expected for q in asks),
            "incorrect pointer contract",
        )
        frames = {p["idx"]: p["sha"] for _, k, p in events if k == "frame"}
        steps = summary["checkpoints"]
        ensure(len(steps) == len(run["checks"]) == 6, "missing checkpoint")
        result[side] = {
            "corrected": run["checks"][0],
            "passed": run["checks"][1:],
            "conditions": run["display"],
            "closed": [x["close"] for x in steps[1:]],
            "press": [x["first_press_ms"] for x in steps[1:]],
            "frames": summary["frames"],
            "events": sum(s["physical"] for s in steps),
            "actions": sum(
                k == "executed" and p.get("physical_events", 0) > 0
                for _, k, p in events
            ),
            "retired": summary["revoked"],
            "revision": summary["shifts"],
            "stale": summary["stale"],
            "invalid": sum(
                k == "idle" and p["reason"] == "invalid" for _, k, p in events
            ),
            "limits": sum(
                k == "result" and p.get("reason") == "length" for _, k, p in events
            ),
            "queries": len(asks),
            "first": frames[asks[0]["idx"]],
            "input_sha": fingerprint(root / "events.jsonl"),
        }
    return {"epochs": receipts, "sides": result, "tag": path.name, "pointer": pointer}


def totals(rows):
    checks = [x for row in rows for x in row["passed"]]
    times = [t for row in rows for t in row["press"] if t is not None]
    return {
        "pass": sum(checks),
        "attempts": len(checks),
        "replaced": sum(r["corrected"] for r in rows),
        "per_task": [sum(r["passed"][i] for r in rows) for i in range(5)],
        "done": sum(t == "done" for r in rows for t in r["closed"]),
        "first_ms": median(times) if times else None,
        "no_press": len(checks) - len(times),
        **{
            k: sum(r[k] for r in rows)
            for k in (
                "frames",
                "events",
                "actions",
                "retired",
                "revision",
                "stale",
                "limits",
                "invalid",
                "queries",
            )
        },
    }


def report(root):
    root = Path(root)
    groups = []
    for series, first, i, j in PAIRS:
        a, b = (
            one(root / (PLAN_PREFIX + suffix), series, first, flag)
            for suffix, flag in [(i, False), (j, True)]
        )
        same = {
            side: a["sides"][side]["first"] == b["sides"][side]["first"]
            for side in a["sides"]
        }
        groups.append(
            {"series": series, "identical_first": same, "standard": a, "described": b}
        )
    table = {}
    for label, portion in [
        ("development", groups[:2]),
        ("reserve", groups[2:]),
        ("all", groups),
    ]:
        table[label] = {}
        for mode in ("standard", "described"):
            subset = [g[mode]["sides"] for g in portion]
            table[label][mode] = {
                "joint": totals([v for sides in subset for v in sides.values()]),
                **{
                    side: totals([s[side] for s in subset])
                    for side in ("workleft", "workright")
                },
            }
    p = root / "focus-comparison.json"
    p.write_text(json.dumps({"groups": groups, "totals": table}, indent=2) + "\n")
    for group in groups:
        print(
            group["series"],
            group["identical_first"],
            [
                sum(d["passed"])
                for z in ("standard", "described")
                for d in group[z]["sides"].values()
            ],
        )
    for mode in ("standard", "described"):
        print(mode, table["all"][mode]["joint"])


if __name__ == "__main__":
    report(sys.argv[1])
