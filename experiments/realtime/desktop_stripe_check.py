"""Audit the monitor on recorded pixels. No simulated model outcomes."""

import json
import sys
from functools import lru_cache
from pathlib import Path

from desktop_audit import ensure
from desktop_cycle import Cycle
from desktop_detail import evidence
from desktop_motion_check import audit, load_image
from desktop_scene import delta, pixels
from desktop_stripe import StripeCycle

ORDER = {
    "B": ("mar", "both"),
    "C": ("sol", "both"),
    "E": ("sol", "stripe"),
    "F": ("mar", "stripe"),
}


def replay(path, stripe):
    with (path / "events.jsonl").open() as f:
        rows = [json.loads(l) for l in f]
    ensure(rows[0][2].get("stripe", False) is stripe, "wrong branch")
    live = StripeCycle() if stripe else Cycle(detail=True)
    replayed = Cycle(detail=True) if stripe else StripeCycle()
    engaged = None
    shift = None
    idx = 0
    ready_for = None
    source = None
    raw = lru_cache(maxsize=32)(lambda sha: load_image(path, sha))
    actual = alternate = aligned = sent = 0
    for t, event, p in rows:
        if event in ("frame", "local_frame"):
            ensure(shift is None, "revision missed")
            idx, sha = p["idx"], p["sha"]
            sent += 1
            if engaged is not None:
                shift = live.change(idx, sha, raw(sha), p["captured"])
                if replayed.change(idx, sha, raw(sha), p["captured"]):
                    alternate += 1
                    replayed.start(idx, sha, raw(sha))
        elif event == "revision" and p["reason"] == "scene":
            ensure(
                p["id"] == engaged
                and shift
                and all(p[k] == v for k, v in shift.items()),
                "unmatched revision",
            )
            shift = None
            engaged = None
            actual += 1
        elif event == "ask":
            ensure(
                idx == p["idx"] and shift is None and engaged is None,
                "request mismatch",
            )
            engaged = p["id"]
            live.start(idx, sha, raw(sha))
            if "parent" not in p or replayed.origin is None or source is None:
                replayed.start(idx, sha, raw(sha))
            source = pixels(raw(sha))
        elif event == "result" and p["id"] == engaged:
            if p["reason"] == "stop":
                ready_for = p["id"]
            else:
                engaged = source = None
        elif event in ("withdraw", "superseded", "revision") and p["id"] == engaged:
            engaged = source = None
        elif event == "execute":
            ensure(
                engaged == p["id"] == ready_for and live.ready and shift is None,
                "wrong dispatch",
            )
            # Recheck against the *actual* source, not a phase representative.
            img = pixels(raw(sha))
            threshold = max(24, round(img.width * img.height * 0.00015))
            difference = delta(source, img)
            ensure(
                difference < threshold
                and not evidence(source, img, difference, threshold),
                "unrelated visible phase",
            )
            aligned += 1
            engaged = source = ready_for = None
    ensure(shift is None and sent, "missing final frame")
    return {
        "live_revisions": actual,
        "offline_alternative": alternate,
        "aligned_including_done": aligned,
        "holds": live.holds,
        "returns": live.returns,
        "reuses": getattr(live, "merged", 0),
        "seconds": round(rows[-1][0] - rows[0][0], 4),
        "sent": sent,
    }


def report(base, letters):
    ensure(letters in ("BC", "BCEF"), "unexpected run order")
    data = {}
    for k in letters:
        folder = Path(base) / ("xmasMotion" + k)
        plan, out = audit(folder)
        ensure((plan["deck"], plan["mode"]) == ORDER[k], "condition mismatch")
        data[k] = {}
        for name, v in out.items():
            record = replay(folder / name, plan["mode"] == "stripe")
            ensure(
                record["live_revisions"] == v["revoked"]
                and record["sent"] == v["frames"],
                "inconsistent audit",
            )
            data[k][name] = record | {
                "correct": int(v["saved"]),
                "intact": int(v["intact"]),
                "early": int(v["detected"] and v["different"]),
                "fine": int(v["fine"] and v["different"]),
                "unneeded": int(v["detected"] and not v["different"]),
                "before": int(v["before"]),
                "done": int(v["closed"] == "done"),
                "changed": int(v["different"]),
                "saved_changed": int(v["saved"] and v["different"]),
                "asks": v["active_asks"],
                "old": len(v["older"]) if v["different"] else 0,
                "stale": v["stale"],
                "signal": v["source"],
                "views": v["pair"],
            }
    totals = {}
    for ids in ("BC", "EF"):
        if ids[0] not in letters:
            continue
        pool = [v for k in ids for v in data[k].values()]
        totals[ids] = {
            n: round(sum(v[n] for v in pool), 4)
            for n in pool[0]
            if n not in ("signal", "views")
        }
        print(ids, totals[ids])
    if "E" in letters:
        for field in ("signal", "views"):
            print(
                field,
                sum(
                    data[a][key][field] == data[b][key][field]
                    for a, b in (("B", "F"), ("C", "E"))
                    for key in data[a]
                ),
            )
    (Path(base) / ("phase-report-" + letters + ".json")).write_text(
        json.dumps({"totals": totals, "sessions": data}, indent=1) + "\n"
    )


if __name__ == "__main__":
    report(*sys.argv[1:])
