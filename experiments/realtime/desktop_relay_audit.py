"""Read-only audit of an operator-selected sequence of model switches."""

import itertools
import json
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_handoff import public
from desktop_interleave import analyze


def trace(events, plan):
    frames = {}
    newly_issued = []
    per = {}
    asks = {}
    signed = set()
    outcomes = {}
    commits = set()
    newest = 0
    for t, k, p in events:
        if k == "frame":
            frames[p["idx"]] = p["sha"]
        if k == "input":
            ensure(p["seq"] > newest, "input order")
            newest = p["seq"]
            if p["kind"] == "commit":
                commits.add(newest)
        if k == "ask":
            rev = p["seq"]
            ensure(
                rev == newest and rev in commits and p["id"] not in asks,
                "bad authority",
            )
            if rev not in per:
                per[rev] = len(per) + 1
                newly_issued.append(
                    {
                        "seq": rev,
                        "provider": plan[min(per[rev], len(plan)) - 1],
                        "requests": 0,
                        "at": t,
                        "executed": 0,
                    }
                )
            turn = per[rev]
            claim = newly_issued[turn - 1]
            claim["requests"] += 1
            asks[p["id"]] = (p, turn, claim["provider"])
        if k == "result":
            key = p["id"]
            q, turn, expected = asks[key]
            ensure(
                key not in outcomes and p.get("route", "").split(":")[0] == expected,
                "wrong provider",
            )
            ensure(q["idx"] == p["idx"] and frames[q["idx"]] == p["sha"], "wrong frame")
            state = public(q, p["sha"])
            for row in p["steps"]:
                ensure(
                    row["provider"] == expected
                    and row["turn"] == turn
                    and row["envelope"] == state
                    and row["ticket"] == key,
                    "bad public context",
                )
                signed.add(key)
            outcomes[key] = p["reason"]
            if p["reason"] == "stop":
                ensure(key in signed, "missing trace")
            if p["reason"] == "cancelled":
                ensure(p.get("text") is None, "cancelled output")
        if k == "execute":
            key = p["id"]
            q, turn, _ = asks[key]
            ensure(
                q["seq"] == newest and key in signed and outcomes[key] == "stop",
                "unauthorized actuation",
            )
            newly_issued[turn - 1]["executed"] += 1
    ensure(set(asks) == set(outcomes), "missing result")
    return {
        "turns": newly_issued,
        "signed": len(signed),
        "total": len(asks),
        "suppressed": sum(v == "cancelled" for v in outcomes.values()),
        "handoffs": sum(
            a["provider"] != b["provider"] for a, b in itertools.pairwise(newly_issued)
        ),
    }


def audit(base):
    root = Path(base)
    plan = json.loads((root / "backend.json").read_text())
    ensure(plan["mode"] == "relay", "wrong run")
    result = {}
    for p in sorted(root.glob("*/events.jsonl")):
        metrics = verify(p.parent)
        ensure(
            metrics["engine"]["receipts"] == metrics["frames"],
            "frames did not reach the continuous runner",
        )
        result[p.parent.name] = {
            **trace(map(json.loads, p.read_text().splitlines()), plan["plan"]),
            "stale": metrics["after_cancel"],
            "received": metrics["frames"],
        }
    ensure(bool(result), "no sessions")
    if "live" in result and (root / "trigger.txt").exists():
        result["live"].update(analyze(base))
    return result


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), ensure_ascii=False))
