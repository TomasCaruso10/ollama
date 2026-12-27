"""Paired audit of the opt-in visual frame limit. Never issues actions.

The reference is an observed answer, not an answer key. The payload
excludes internal tokens. Use actual desktop trials for task success.
"""

import base64
import hashlib
import json
import math
import statistics
import sys

from bench import OUT
from desktop_actions import parse
from desktop_audit import ensure
from desktop_prefix import signature, validate
from desktop_reactive import turn_payload


def emit(tag, batch):
    rows = validate(tag, batch)
    data = [
        [
            x["ticket"],
            x["sha"],
            x["prompt"],
            x["tokens"],
            x["cached"],
            x["eval_count"],
            x["finish"],
            x.get("message"),
            round(x["elapsed"] * 1000, 2),
            x["work"].get("allowance", 0),
            x["work"].get("at_limit", False),
        ]
        for x in rows
    ]
    print(json.dumps({"data": data}, separators=(",", ":")))


def load(data, samples, effort):
    rows = []
    cap = None
    for i, ((sha, q), raw) in enumerate(zip(samples["queries"], data, strict=True), 1):
        ticket, key, prompt, n, cached, out, finish, reply, ms, limit, hit = raw
        ensure(
            sha == key
            and ticket == i
            and hashlib.sha256(
                base64.b64decode(samples["pool"][sha], validate=True)
            ).hexdigest()
            == sha,
            "image or order",
        )
        if cap is None:
            cap = limit
        p = turn_payload(q, effort, allowance=limit)
        ensure(prompt == signature(p) and limit == cap, "mixed parameters or prompt")
        ensure(
            type(hit) is bool
            and (not hit or limit > 0)
            and 0 <= cached < n
            and 0 <= out <= p["budget"]
            and math.isfinite(ms)
            and ms >= 0,
            "invalid sample",
        )
        ensure(
            (finish == "length" and reply is None)
            or (finish == "eos" and isinstance(reply, str)),
            "incomplete reply",
        )
        try:
            parse(reply, q["size"])
            valid = True
        except ValueError:
            valid = False
        rows.append((n, ms, limit, hit, finish, valid, reply, cached))
    ensure(bool(rows), "empty run")
    return rows


def compare(samples, effort, source):
    ref = None
    results = {}
    for tag, receipt in source.items():
        items = load(receipt["data"], samples, effort)
        if ref is None:
            ref = items
            ensure(ref[0][2] == 0, "first receipt must be the uncapped control")
        ensure(
            [x[0] for x in ref] == [x[0] for x in items], "different prompt token count"
        )
        pairs = list(zip(ref, items, strict=True))
        results[tag] = {
            "limit": items[0][2],
            "n": len(items),
            "reached": sum(x[3] for x in items),
            "closed": sum(x[4] == "eos" for x in items),
            "syntax": sum(x[5] for x in items),
            "same_literal_eos": sum(
                x[4] == y[4] == "eos" and x[6] == y[6] for x, y in pairs
            ),
            "same_reuse": sum(x[7] == y[7] for x, y in pairs),
            "median_ms": round(statistics.median(x[1] for x in items), 2),
            "median_pair_saving_ms": round(
                statistics.median(x[1] - y[1] for x, y in pairs), 2
            ),
        }
    return results


def score(batch, effort, *tags):
    samples = json.loads((OUT / (batch + ".input.json")).read_bytes())
    series = {
        tag: json.loads((OUT / "xmas" / (tag + ".limited.json")).read_bytes())
        for tag in tags
    }
    for tag, r in compare(samples, effort, series).items():
        print(tag, r)


if __name__ == "__main__":
    {"emit": emit, "score": score}[sys.argv[1]](*sys.argv[2:])
