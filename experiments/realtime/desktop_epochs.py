"""Independent logical barriers across a multi-desktop trace."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure


def limits(events, relay=False):
    ensure(events and events[0][1] == "goal" and events[-1][1] == "end", "open segment")
    marker = events[0][2].get("cleared")
    ensure(
        isinstance(marker, list)
        and len(marker) == 2
        and all(type(n) is int and n >= 0 for n in marker),
        "missing epoch receipt",
    )
    frame, job = marker
    known = set()
    inputs = set()
    results = set()
    delivered = set()
    for _, k, p in events[1:]:
        if k == "frame":
            ensure(p["idx"] == frame + 1, "old frame or skipped frame")
            frame = p["idx"]
            known.add(frame)
        if k in ("ask", "prime", "reserve"):
            ensure(p["id"] > marker[1] and p["idx"] in known, "stale input")
            inputs.add(p["id"])
            if not relay or k == "reserve":
                job = max(job, p["id"])
        if k == "result":
            key = p["id"]
            ensure(key in inputs and key not in results, "foreign completion")
            results.add(key)
            if relay and p.get("route", "").startswith("mlx:"):
                job = max(job, key)
            for part in p.get("steps", []):
                for prior in part.get("memory", []):
                    ensure(prior[0] in delivered and prior[1] in known, "foreign turn")
                for tag in ("earlier", "changes"):
                    ensure(set(part.get(tag, []) or []) <= known, "foreign view")
        if k == "executed":
            ensure(p["id"] in results, "unverified input")
            delivered.add(p["id"])
    ensure(len(known) > 0, "no camera samples")
    return {
        "first": marker,
        "last": [frame, job],
        "inputs": sorted(inputs),
        "frames": len(known),
    }


def contiguous(bounds):
    mark = [0, 0]
    latest = 0
    for entry in sorted(bounds, key=lambda e: e["first"][0]):
        ensure(entry["first"] == mark, "epoch drift")
        if entry["inputs"]:
            ensure(entry["inputs"][0] > latest, "ticket collision")
            latest = entry["inputs"][-1]
        mark = entry["last"]
    return mark


def inspect(path):
    base = Path(path)
    relay = json.loads((base / "backend.json").read_text())["mode"] == "relay"
    cases = {
        log.parent.name: limits(
            [json.loads(x) for x in log.read_text().splitlines()], relay
        )
        for log in sorted(base.glob("*/events.jsonl"))
    }
    ensure(bool(cases), "no epochs")
    final = contiguous(cases.values())
    return {
        "resets": len(cases),
        "watermark": final,
        "sent": sum(v["frames"] for v in cases.values()),
    }


if __name__ == "__main__":
    for tag in sys.argv[1:]:
        print(Path(tag).name, inspect(tag))
