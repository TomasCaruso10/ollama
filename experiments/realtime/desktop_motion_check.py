"""Replay observed camera prefixes, audit withdrawals and files after shutdown."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_cycle import Cycle
from desktop_epochs import inspect
from desktop_motion import PERIOD, SWITCH, plan
from desktop_recall import reference_pixels
from desktop_scene import delta, pixels
from desktop_subtle_check import saved_state

LIMIT = 1 + (((SWITCH - 1) // PERIOD) + 1) * PERIOD


def load_image(path, key):
    ensure(len(key) == 64 and key.isalnum(), "invalid digest")
    raw = (path / (key + ".jpg")).read_bytes()
    ensure(hashlib.sha256(raw).hexdigest() == key, "JPEG mismatch")
    return raw


def replay(path, data, detail):
    observer = Cycle(detail=detail)
    updates = []
    ready = []
    ensure(len(data) >= LIMIT, "truncated stimulus")
    last = -float("inf")
    for i, (t, h) in enumerate(data[: LIMIT - 1], 1):
        ensure(t > last, "frame clock")
        last = t
        raw = load_image(path, h)
        if i == 1:
            observer.start(i, h, raw)
        else:
            change = observer.change(i, h, raw, t)
            if change is not None:
                updates.append((i, change))
                observer.start(i, h, raw)
        ready.append(observer.ready)
    return {
        "holds": observer.holds,
        "returns": observer.returns,
        "changes": [i for i, _ in updates],
        "fine": [i for i, c in updates if "shape" in c],
        "early": any(i >= SWITCH for i, _ in updates),
        "lease_ready": sum(ready[SWITCH - 1 :]),
    }


def camera(path, trace, plan_item):
    frames = trace["frames"]
    ensure(not trace["lost"], "missing source window")
    ensure(
        trace["changes"][: 1 + (SWITCH - 1) // PERIOD + 1]
        == [[t, 0, 16 * (((t - 1) // PERIOD) % 2)] for t in range(1, SWITCH, PERIOD)]
        + [[SWITCH, 1, 0]],
        "wrong calibrated motion",
    )
    a, b = (frames[i - 1][1] for i in (SWITCH - 1, SWITCH))
    region = [reference_pixels(path, h) for h in (a, b)]
    return {
        "different": plan_item["before"] != plan_item["after"],
        "visible": region[0] != region[1],
        "source": region,
        "pair": [a, b],
        "pixels": delta(*(pixels(load_image(path, h)) for h in [a, b])),
        "time": round(frames[SWITCH - 1][0] - frames[0][0], 3),
        **{
            mode: replay(path, frames, fine)
            for mode, fine in (("cycle", False), ("both", True))
        },
    }


def calibration(base, key):
    base = Path(base)
    for name, item in plan(key, "both")["cases"].items():
        case = base / name
        facts = camera(case, json.loads((case / "sequence.json").read_text()), item)
        print(
            name,
            facts["different"],
            facts["visible"],
            facts["pixels"],
            facts["cycle"]["changes"],
            facts["both"]["fine"],
            facts["both"]["holds"],
        )


def outcome(folder, goal, detail, stripe=False):
    m = verify(folder)
    seq = [
        json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()
    ]
    flags = seq[0][2]
    ensure(flags.get("stripe", False) is stripe, "wrong phase monitor")
    ensure(
        flags.get("detail", False) == detail and flags.get("cycle") is True,
        "monitor changed",
    )
    ensure(
        [p["text"] for _, k, p in seq if k == "input" and p["kind"] != "stop"]
        == [goal["message"]],
        "other instructions",
    )
    starts = {p["id"]: p for _, k, p in seq if k == "ask"}
    ensure(
        starts and all(x["goal"] == goal["message"] for x in starts.values()),
        "wrong request",
    )
    frames = [p for _, k, p in seq if k in ("frame", "local_frame")]
    trace = json.loads((folder / "shifts.json").read_text())
    ensure(len(frames) == trace.pop("frames"), "scene tick count mismatch")
    trace["frames"] = [[p["captured"], p["sha"]] for p in frames]
    row = camera(folder, trace, goal)
    lo = frames[SWITCH - 1]
    offsets = {p["idx"]: i for i, p in enumerate(frames, 1)}
    ensure(len(offsets) == len(frames), "duplicate camera frame")
    shifts = [
        p
        for _, k, p in seq
        if k == "revision"
        and p["reason"] == "scene"
        and SWITCH <= offsets[p["new"]] < LIMIT
        and offsets[p["origin"]] < SWITCH
    ]
    gestures = [
        (t, p) for t, k, p in seq if k == "execute" and p["op"] not in ("WAIT", "DONE")
    ]
    old = [
        p["id"]
        for t, p in gestures
        if t >= lo["captured"] and offsets[starts[p["id"]]["idx"]] < SWITCH
    ]
    row.update(saved_state(folder / "home", goal))
    row.update(
        detected=bool(shifts),
        fine=any("shape" in p for p in shifts),
        before=any(offsets[x["idx"]] < SWITCH for x in starts.values()),
        affected=any("shape" in p and offsets[p["new"]] == SWITCH for p in shifts),
        older=old,
        actions=m["executed"],
        frames=m["frames"],
        closed=m["closed"],
        revoked=m["scene_revisions"],
        stale=m["after_cancel"],
        fresh_ask=any(offsets[x["idx"]] >= SWITCH for x in starts.values()),
        active_asks=len(starts),
    )
    return row


def audit(base):
    base = Path(base)
    spec = json.loads((base / "plan.json").read_text())
    ensure(spec == plan(spec["deck"], spec["mode"]), "design changed")
    ensure(
        json.loads((base / "backend.json").read_text())
        == {
            "event": "ready",
            "binary": "realtime23",
            "mode": "reason-minimal",
            "backend": "Inkling",
        },
        "wrong backend",
    )
    ensure(inspect(base)["resets"] == len(spec["cases"]), "incomplete sequence")
    data = {}
    for name, item in spec["cases"].items():
        row = outcome(
            base / name, item, spec["mode"] != "cycle", spec["mode"] == "stripe"
        )
        data[name] = row
        print(
            name,
            row["time"],
            row["different"],
            row["visible"],
            row["pixels"],
            row["both"]["holds"],
            row["detected"],
            row["fine"],
            row["older"],
            row["saved"],
            row["closed"],
        )
    Path(str(base) + ".motion.json").write_text(json.dumps(data, indent=2) + "\n")
    return spec, data


def compare(*paths):
    by_mode = {}
    for path in paths:
        spec, data = audit(path)
        key = (spec["deck"], spec["mode"])
        ensure(key not in by_mode, "duplicate condition")
        by_mode[key] = data
    counts = Counter()
    for bank in ("mar", "sol"):
        pair = [by_mode[bank, mode] for mode in ("cycle", "both")]
        for name, a in pair[0].items():
            b = pair[1][name]
            counts["same_reference"] += a["source"] == b["source"]
            counts["same_screen"] += a["pair"] == b["pair"]
            for mode, q in zip(("cycle", "both"), (a, b), strict=True):
                counts[mode + "_changed"] += q["different"]
                counts[mode + "_saved"] += q["different"] and q["saved"]
                counts[mode + "_old_actions"] += len(q["older"])
                counts[mode + "_detected"] += q["different"] and q["detected"]
                counts[mode + "_fine"] += q["different"] and q["fine"]
                counts[mode + "_first_fine"] += q["different"] and q["affected"]
                counts[mode + "_false"] += not q["different"] and q["detected"]
                counts[mode + "_held"] += bool(q["both"]["holds"])
                counts[mode + "_stale"] += q["stale"]
    print(dict(counts))


if __name__ == "__main__":
    {"calibration": calibration, "audit": audit, "compare": compare}[sys.argv[1]](
        *sys.argv[2:]
    )
