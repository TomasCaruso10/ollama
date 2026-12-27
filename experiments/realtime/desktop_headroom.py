"""Post-run only: compare public task results with a longer native turn."""

import hashlib
import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief import binary, spec
from desktop_brief_check import SIDES, audit
from desktop_contract import guide
from desktop_contract_check import DEVICE, add
from desktop_contract_check import LOCK as CONTROL_HASH
from desktop_contract_check import freeze as controls

GROUPS = {"G": "prado", "J": "pampa", "C": "playa", "B": "marea"}
LONG = DEVICE + "-room384"
LOCK = "031b449247d1f1d48dbe2a954aa096e0e3e38e57d9c762a04e13b356155e7377"


def freeze():
    payload = {
        "plan": Path(__file__).with_name("MARGEN.md").read_text(),
        "base": controls(),
        "modes": [[mode, binary(mode)] for mode in (DEVICE, LONG)],
        "series": [[k, spec(v)] for k, v in GROUPS.items()],
        "device": guide("device"),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def facts(rows, room):
    ensure(room in (0, 384), "other limit")
    ends = {}
    gestures = []
    asks = []
    for _, event, r in rows:
        if event == "ask":
            asks.append(r["sha"] if "sha" in r else r["idx"])
        if event == "execute":
            gestures.append([r["op"], r.get("args", [])])
        if event != "result" or r["reason"] not in ("stop", "length"):
            continue
        steps = r["steps"]
        ensure(
            1 <= len(steps) <= 40
            and [x["step"] for x in steps] == list(range(len(steps))),
            "step discontinuity",
        )
        b = steps[-1]
        ensure(
            r["id"] not in ends
            and b.get("headroom", 0) == room
            and type(b.get("headroom", 0)) is int,
            "missing receipt",
        )
        n = b["eval_count"]
        ensure(type(n) is int and 0 <= n <= 512 + room, "decode limit")
        stopped = r["reason"] == "stop"
        ensure(
            (stopped and b["finish"] == "eos" and type(r["text"]) is str)
            or (not stopped and b["finish"] == "length" and r["text"] is None),
            "bad end",
        )
        ends[r["id"]] = (n, stopped)
    ensure(ends, "no results")
    return {
        "decoded": sum(n for n, _ in ends.values()),
        "turns": len(ends),
        "over": sum(n > 512 for n, _ in ends.values()),
        "added_complete": sum(n > 512 and ok for n, ok in ends.values()),
        "added_tokens": sum(max(0, n - 512) for n, _ in ends.values()),
        "latest": max(n for n, _ in ends.values()),
        "calls": len(asks),
    }, gestures


def read(path, room):
    rows = [json.loads(x) for x in (path / "events.jsonl").read_text().splitlines()]
    facts0, gestures = facts(rows, room)
    images = {p["idx"]: p["sha"] for _, k, p in rows if k == "frame"}
    return facts0, gestures, [images[p["idx"]] for _, k, p in rows if k == "ask"]


def prefix(a, b):
    return next(
        (n for n, (x, y) in enumerate(zip(a, b, strict=False)) if x != y),
        min(len(a), len(b)),
    )


def report(base, keys):
    ensure(controls() == CONTROL_HASH and freeze() == LOCK, "changed protocol")
    ensure(keys in ("GJ", "GJCB"), "incomplete plan")
    root = Path(base)
    cohorts = [[], []]
    pairs = []
    for k in keys:
        paths = [root / (f"xmas{title}" + k) for title in ("Contract", "Room")]
        for i, mode in enumerate((DEVICE, LONG)):
            cohorts[i].append(audit(paths[i], GROUPS[k], mode))
        for side in SIDES:
            rows = [c[-1]["items"][side] for c in cohorts]
            a, b = [
                read(path / ("brief" + side), n)
                for path, n in zip(paths, (0, 384), strict=True)
            ]
            for r, record in zip(rows, (a, b), strict=True):
                ensure(
                    r["first"] == record[2][0] and r["queries"] == record[0]["calls"],
                    "different audit",
                )
            pairs.append(
                {
                    "id": k + "-" + side,
                    "initial_same": a[2][0] == b[2][0],
                    "same_inputs_prefix": prefix(a[1], b[1]),
                    "old_actions": len(a[1]),
                    "same_jpegs_prefix": prefix(a[2], b[2]),
                    "old_views": len(a[2]),
                    "outcomes": [r["all"] for r in rows],
                    "closure": [r["closed"] for r in rows],
                    "details": [a[0], b[0]],
                }
            )
    totals = []
    for j, c in enumerate(cohorts):
        counts = add(c)
        counts.update(
            {
                k: sum(p["details"][j][k] for p in pairs)
                for k in ("over", "added_complete", "added_tokens", "decoded", "turns")
            }
        )
        counts["used_in"] = sum(p["details"][j]["over"] > 0 for p in pairs)
        counts["solved_using"] = sum(
            p["details"][j]["over"] > 0 and p["outcomes"][j] for p in pairs
        )
        totals.append(counts)
    result = {"pairs": pairs, "totals": totals, "design": LOCK}
    (root / ("headroom-" + keys + ".json")).write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print("Initial JPEG matches", sum(p["initial_same"] for p in pairs), len(pairs))
    print(totals)


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        print(freeze())
    elif sys.argv[1] == "report":
        report(*sys.argv[2:])
