"""Portable, offline accounting for temporal groups. No actor imports or labels.

Reports cache reuse on all completed evaluations, on those with a delivered
prefix, and on the exact intersection of public visual inputs. No inferring
a cache hit from an annotation, end marker, or a successful action.
"""

import collections
import hashlib
import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_epochs import inspect
from desktop_metrics import distribution


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def restore(history, record, all_rows):
    widths = []
    views = []
    turns = []
    for idx, frame in history:
        old = all_rows[idx]
        ensure(frame == old["frame"], "memory refers to a different image")
        views.extend(old["views"])
        turns.append([old["public"], old["reply"]])
        widths.append(len(old["views"]))
    widths.append(len(record["views"]))
    views.extend(record["views"])
    return widths, digest([turns, record["public"], widths, views])


def check(history, meta, prior, grouped, widths):
    marks = meta.get("history_ends")
    if marks is not None:
        ensure(
            len(marks) == 2 and marks[0] > 0 and len(history) > 0, "unexpected offset"
        )
        last = 0
        for i, end in enumerate(marks):
            if end:
                ensure(
                    i < len(history)
                    and end > last
                    and end == prior[history[i][0]]["tokens"]
                    and end < meta["tokens"],
                    "bad offset",
                )
            last = end
    if grouped and history:
        ensure(
            meta.get("view_groups") == widths + [0] * (3 - len(widths)),
            "wrong group plan",
        )
    else:
        ensure("view_groups" not in meta, "unrequested plan")
    ensure(0 <= meta["cached"] < meta["tokens"], "bad cache count")


def audit_case(folder, grouped):
    info = verify(folder)
    queries = {}
    frames = {}
    prior = {}
    for line in (folder / "events.jsonl").read_text().splitlines():
        _, k, p = json.loads(line)
        key = p.get("id")
        if k == "frame":
            frames[p["idx"]] = p["sha"]
        if k == "ask":
            queries[key] = p
        if k != "result" or p.get("reason") not in ("stop", "length"):
            continue
        steps = p["steps"]
        last = steps[-1]
        history = steps[0].get("memory", [])
        q = queries[key]
        public = {
            name: q.get(name) for name in ("size", "goal", "past", "partial", "turns")
        }
        current = {
            "public": public,
            "views": [frames[i] for i in [*last.get("changes", []), q["idx"]]],
            "frame": q["idx"],
            "reply": p.get("text"),
            "tokens": last["tokens"],
        }
        widths, signature = restore(history, current, prior)
        check(history, last, prior, grouped, widths)
        row = {
            "case": folder.name,
            "id": key,
            "signature": signature,
            "widths": widths,
            "reason": p["reason"],
            "cached": last["cached"],
            "prefill": last["prefill_us"] / 1e6,
            "eval": last["eval_us"] / 1e6,
            "mac": last["elapsed_us"] / 1e6,
            "closed": p["reason"] == "stop",
            "marks": last.get("history_ends", []),
            "tokens": last["tokens"],
            "output": last["eval_count"],
            "reply_sha": digest(p.get("text")),
        }
        current["summary"] = row
        prior[key] = current
    return [x["summary"] for x in prior.values()], info["after_cancel"]


def stats(rows):
    subset = list(rows)
    return {
        "n": len(subset),
        "hits": sum(r["cached"] > 0 for r in subset),
        "announced": sum(bool(r["marks"]) for r in subset),
        "cached": sum(r["cached"] for r in subset),
        "input": sum(r["tokens"] for r in subset),
        "output": sum(r["output"] for r in subset),
        "closed": sum(r["closed"] for r in subset),
        **{k: distribution([r[k] for r in subset]) for k in ("prefill", "eval", "mac")},
    }


def compare(a, b):
    pool = collections.defaultdict(collections.deque)
    for item in b:
        pool[(item["case"], item["signature"])].append(item)
    matched = []
    for item in a:
        q = pool.get((item["case"], item["signature"]))
        if q:
            matched.append((item, q.popleft()))
    return {
        "a": stats(r[0] for r in matched),
        "b": stats(r[1] for r in matched),
        "identical": sum(
            (x["reply_sha"], x["reason"]) == (y["reply_sha"], y["reason"])
            for x, y in matched
        ),
        "same_length": sum(x["tokens"] == y["tokens"] for x, y in matched),
        "median_delta_prefill_ms": round(
            statistics.median((y["prefill"] - x["prefill"]) * 1000 for x, y in matched),
            2,
        )
        if matched
        else None,
        "pairs": [[x["case"], x["id"], y["id"]] for x, y in matched],
    }


def single(path):
    base = Path(path)
    meta = json.loads((base / "backend.json").read_text())
    epoch = inspect(base)
    records = []
    for f in sorted(base.glob("*/events.jsonl")):
        items, stale = audit_case(f.parent, "grouped" in meta["mode"])
        ensure(stale == 0, "cancelled delivery")
        records.extend(items)
    with_history = [r for r in records if len(r["widths"]) > 1]
    ans = {
        "run": base.name,
        "backend": meta,
        "epoch": epoch,
        "all": stats(records),
        "prior": stats(with_history),
        "multiple": stats(r for r in with_history if max(r["widths"]) > 1),
        "rows": records,
    }
    Path(str(base) + ".groups.json").write_text(json.dumps(ans, indent=2))
    for key in ("all", "prior", "multiple"):
        z = ans[key]
        print(
            base.name,
            key,
            z["hits"],
            "/",
            z["n"],
            z["cached"],
            "/",
            z["input"],
            z["prefill"].get("p50_ms"),
        )
    return ans


def report(one, two=None):
    a = single(one)
    if not two:
        return
    b = single(two)
    ensure(
        a["backend"]["binary"] == b["backend"]["binary"]
        and a["backend"]["mode"].replace("-grouped", "")
        == b["backend"]["mode"].replace("-grouped", ""),
        "different backend",
    )
    ensure(
        (Path(one) / "plan.json").read_bytes()
        == (Path(two) / "plan.json").read_bytes(),
        "different plans",
    )
    ans = {"runs": [a["run"], b["run"]]}
    for key, cut in (("all", 0), ("prior", 1)):
        out = compare(
            *([x for x in d["rows"] if len(x["widths"]) > cut] for d in (a, b))
        )
        ans[key] = out
        print(
            key,
            "paired",
            out["a"]["n"],
            "identical",
            out["identical"],
            "median delta prefill",
            out["median_delta_prefill_ms"],
        )
    Path(str(two) + ".vs-" + a["run"] + ".json").write_text(json.dumps(ans, indent=2))


if __name__ == "__main__":
    report(*sys.argv[1:])
