"""Recompute one public-evidence index over the closed, local X11 trials.

No inference, no labels read by the agent. A file check is optional: the
desktop families have different outcome tests, so no pooled success score
is inferred. Interrupted trials remain visible with a hash and a category.
"""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure
from desktop_metrics import audit_case

FIELDS = (
    "sent",
    "ack",
    "transport_only",
    "engine_ack",
    "physical",
    "characters",
    "typed",
    "interrupted",
    "after_cancel",
    "cancelled",
    "during",
    "linked",
    "queries",
    "referenced",
    "stalls",
    "wakes",
    "staged",
    "retired",
    "released",
    "commands",
    "nontrivial",
    "visual_revisions",
    "drafts",
    "done",
)
PROOFS = (
    "events.jsonl",
    "initial.png",
    "final.png",
    "initial-view.png",
    "final-view.png",
    "shifts.json",
    "switches.json",
    "cue.json",
    "change.json",
    "stimulus.json",
)
PLANS = (
    "backend.json",
    "plan.json",
    "cases.json",
    "design.json",
    "trigger.txt",
    "sent.json",
)


def digest(d):
    return hashlib.sha256(d).hexdigest()


def proofs(path, fields):
    result = {}
    for name in fields:
        file = path / name
        ensure(not file.is_symlink(), "unsafe source")
        if file.is_file():
            result[name] = digest(file.read_bytes())
    return result


def last_event(data):
    lines = data.rstrip().rsplit(b"\n", 1)
    if not lines[-1]:
        return "empty"
    try:
        event = json.loads(lines[-1])
    except (ValueError, UnicodeError):
        return "truncated"
    if not isinstance(event, list) or len(event) != 3 or not isinstance(event[1], str):
        return "truncated"
    if event[1] == "end":
        return "end"
    return "open"


def summarize(folder):
    raw = proofs(folder, PROOFS)
    marker = last_event((folder / "events.jsonl").read_bytes())
    if marker != "end":
        return {"status": "incomplete", "tail": marker, "proofs": raw}
    try:
        case = audit_case(folder)
        ensure(raw["events.jsonl"] == case["hash"], "record changed during analysis")
        totals = {k: v for k, v in case["totals"].items() if k in FIELDS}
        ensure(
            totals["ack"] == totals["sent"] and not totals["after_cancel"],
            "bad delivery",
        )
        return {
            "status": "verified",
            "closed": case["closed"],
            "totals": totals,
            "file": case["file_check"],
            "seconds": case["active_s"],
            "proofs": raw,
        }
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AssertionError,
        StopIteration,
        ZeroDivisionError,
    ) as e:
        return {"status": "rejected", "issue": type(e).__name__, "proofs": raw}


def scan(base):
    counts = Counter()
    totals = Counter()
    endings = Counter()
    rows = {}
    for folder in sorted(base.glob("xmas*")):
        if (
            not folder.is_dir()
            or folder.is_symlink()
            or not re.fullmatch(r"xmas[A-Za-z0-9]+", folder.name)
        ):
            continue
        files = sorted(folder.glob("*/events.jsonl"))
        if not files:
            continue
        tags = proofs(folder, PLANS)
        cases = {}
        for file in files:
            case = file.parent
            ensure(
                not case.is_symlink() and file.is_file() and not file.is_symlink(),
                "unsafe event source",
            )
            r = summarize(case)
            if "backend.json" not in tags and r["status"] == "verified":
                r = {"status": "unattributed", "proofs": r["proofs"]}
            counts[r["status"]] += 1
            if r["status"] == "verified":
                endings[r["closed"]] += 1
                totals.update(r["totals"])
            cases[case.name] = r
        rows[folder.name] = {"manifest": tags, "cases": cases}
    return {
        "method": 1,
        "sessions": dict(counts),
        "verified_totals": dict(totals),
        "verified_endings": dict(endings),
        "runs": rows,
    }


def snapshot(base):
    result = scan(base)
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    checksum = digest(payload)
    path = base / ("catalog-" + checksum[:16] + ".json")
    if not path.exists():
        with path.open("xb") as f:
            f.write(payload)
    ensure(digest(path.read_bytes()) == checksum, "file modified")
    print(path, checksum)
    print({k: v for k, v in result.items() if k != "runs"})
    for run, entry in result["runs"].items():
        for name, row in entry["cases"].items():
            if row["status"] != "verified":
                print(run, name, row["status"], row.get("issue", row.get("tail")))
    return result


if __name__ == "__main__":
    data = snapshot(Path(sys.argv[1]))
    if data["sessions"].get("rejected", 0):
        sys.exit(2)
