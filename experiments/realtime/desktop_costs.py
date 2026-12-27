"""Offline split of native visual turns by termination. No reasoning text.

runner times are the runner's own elapsed clocks, not a GPU profiler. A
cancellation does not necessarily return work counters; never treat an
unmeasured cancellation as a free or completed inference.
"""

import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure
from desktop_epochs import inspect
from desktop_metrics import audit_case, distribution

FIELDS = ("cached", "tokens", "eval_count", "elapsed_us", "prefill_us", "eval_us")


def measured(result):
    reason = result["reason"]
    if reason not in ("length", "stop"):
        return
    last = result["steps"][-1]
    ensure(
        last["finish"] == ("eos" if reason == "stop" else "length"), "wrong terminal"
    )
    ensure(all(type(last[k]) is int and last[k] >= 0 for k in FIELDS), "invalid count")
    ensure(
        last["cached"] <= last["tokens"]
        and last["elapsed_us"] >= max(last["eval_us"], last["prefill_us"]),
        "impossible counters",
    )
    return {"reason": reason, **{field: last[field] for field in FIELDS}}


def summarize(entries):
    if not entries:
        return {"n": 0}
    out = {"n": len(entries), "cache_hit": sum(r["cached"] > 0 for r in entries)}
    for k in FIELDS:
        if k.endswith("_us"):
            out[k[:-3]] = distribution([r[k] / 1e6 for r in entries])
            out[k[:-3]]["total_s"] = round(sum(r[k] for r in entries) / 1e6, 4)
        else:
            out[k] = {
                "median": statistics.median(r[k] for r in entries),
                "total": sum(r[k] for r in entries),
            }
    return out


def collect(path):
    ensure(inspect(path)["sent"] > 0, "empty group")
    counts = Counter()
    measured_turns = []
    hashes = {}
    for log in sorted(path.glob("*/events.jsonl")):
        proof = audit_case(log.parent)
        data = log.read_bytes()
        ensure(proof["hash"] == hashlib.sha256(data).hexdigest(), "log changed")
        hashes[log.parent.name] = proof["hash"]
        for raw in data.splitlines():
            _, kind, p = json.loads(raw)
            if kind == "result":
                counts[p["reason"]] += 1
                end = measured(p)
                if end:
                    measured_turns.append(end)
    return counts, measured_turns, hashes


def report(paths):
    entries = []
    counts = Counter()
    stamps = {}
    for path in paths:
        path = Path(path)
        ensure(path.name not in stamps, "duplicate group")
        counters, sample, keys = collect(path)
        stamps[path.name] = keys
        entries.extend(sample)
        counts.update(counters)
    totals = {
        tag: summarize([e for e in entries if tag == "all" or tag == e["reason"]])
        for tag in ("stop", "length", "all")
    }
    return {
        "verified": stamps,
        "outcomes": dict(counts),
        "unmeasured": sum(counts.values()) - len(entries),
        **totals,
    }


if __name__ == "__main__":
    print(json.dumps(report(sys.argv[1:]), indent=2, sort_keys=True))
