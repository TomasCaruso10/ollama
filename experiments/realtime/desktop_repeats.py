"""Post-run input repetition. No access to the control loop or evaluation labels.

This deliberately does not guess focus, change keys or label anything
wrong. Repeating a key such as an arrow or Backspace can be appropriate.
Only *complete* input events under the same instruction are comparable.
Placement, code, masks and timing are not sent to the live client.
"""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure
from desktop_metrics import audit_case
from desktop_scene import delta, pixels


def stretches(rows, read):
    proposals = {}
    operations = {}
    frames = {}
    advances = Counter()
    spans = []
    previous = None
    uninterrupted = 0
    for _, event, p in rows:
        key = p.get("id")
        if event in ("input", "interrupted", "goal"):
            previous = None
            uninterrupted = 0
        if event == "frame":
            frames[p["idx"]] = p["sha"]
        if event == "result":
            proposals[key] = p
        if event == "execute":
            operations[key] = (p["op"], tuple(p["args"]))
        if event != "executed" or not p.get("physical_events"):
            continue
        result = proposals[key]
        op = operations[key]
        advances["physical"] += 1
        seq = p["seq"]
        digest = result["sha"]
        ensure(
            re.fullmatch(r"[a-f0-9]{64}", digest) and frames[result["idx"]] == digest,
            "unverified action view",
        )
        repeated = False
        if previous and previous[0] == seq:
            _, last_key, last_op, ref = previous
            advances["pairs"] += 1
            if last_op == op:
                repeated = True
                before = read(ref)
                after = read(digest)
                ensure(
                    hashlib.sha256(before).hexdigest() == ref
                    and hashlib.sha256(after).hexdigest() == digest,
                    "changed image",
                )
                first = pixels(before)
                count = 0 if before == after else delta(first, pixels(after))
                threshold = max(24, round(first.width * first.height * 0.00015))
                advances["same_event"] += 1
                advances["same_jpeg"] += int(before == after)
                advances["same_event_small_delta"] += int(count < threshold)
                spans.append(
                    {
                        "parent": last_key,
                        "later": key,
                        "op": op[0],
                        "exact": before == after,
                        "delta": count,
                        "threshold": threshold,
                    }
                )
        uninterrupted = uninterrupted + 1 if repeated else 1
        advances["longest"] = max(advances["longest"], uninterrupted)
        previous = (seq, key, op, digest)
    return {"counts": dict(advances), "adjacent": spans}


def report(paths):
    totals = Counter()
    cases = {}
    longest = 0
    for home in paths:
        for name in ("briefleft", "briefright"):
            path = home / name
            info = audit_case(path)
            ensure(info["totals"]["after_cancel"] == 0, "input after cancel")
            rows = [
                json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()
            ]
            marks = stretches(
                rows, lambda sha, path=path: (path / (sha + ".jpg")).read_bytes()
            )
            key = home.name + "/" + name
            ensure(key not in cases, "duplicate scene")
            cases[key] = marks
            counts = marks["counts"]
            longest = max(longest, counts.get("longest", 0))
            totals.update({k: v for k, v in counts.items() if k != "longest"})
    return {
        "episodes": len(cases),
        "longest": longest,
        "counts": dict(totals),
        "cases": cases,
    }


if __name__ == "__main__":
    print(json.dumps(report(map(Path, sys.argv[1:])), indent=2))
