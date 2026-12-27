"""After-session only. Paired development checks; no task or command generation."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_recovery_family_check import FRESH, manifest
from desktop_recovery_second import CASES
from desktop_tandem_check import content

LOCKS = {
    "revFresh": "a0149ed1b09c9bf61de9fbfc04e62624c259a7df7a2b0a43fdb04c7d96714dda",
    "revCaution": "f23924652295d3b6dfaf4c921fce52fd6590c7761cd608c92ee9bd5e4fd6e961",
}
K = "cf21e25167e478b5a1da237c78648bdccdeda3573aee74c6318a3cd115307a2f"


def protected(home, job):
    """Detect changes to original, non-target names and bytes at close."""
    _, files, _, note = CASES[job]
    excluded = {"job04": "rio.txt", "job06": "ficha.txt"}.get(job)
    changed = []
    if FRESH[job][0] is None and content(home / "Referencia.txt") != note.encode():
        changed.append("Referencia.txt")
    work = home / "work"
    for name, item in files.items():
        if name == excluded:
            continue
        path = work / name
        if isinstance(item, dict):
            if path.is_symlink() or not path.is_dir():
                changed.append(name)
            else:
                for file, text in item.items():
                    if content(path / file) != text.encode():
                        changed.append(name + "/" + file)
        elif content(path) != item.encode():
            changed.append(name)
    return changed


def trace(events):
    """Use input and response history up to (not including) first changed hint."""
    answers = {p["id"]: p for _, k, p in events if k == "result"}
    sequence, after = [], []
    first = check = None
    for _, kind, data in events:
        if kind == "ask":
            hint = (data.get("review") or [None])[0]
            result = answers[data["id"]]
            if first is None:
                if hint in ("length", "verify"):
                    first = hint
                    sequence.append((hint, result["sha"]))
                else:
                    sequence.append(
                        (hint, result["sha"], result["reason"], result["text"])
                    )
            if hint == "verify":
                check = data["id"]
        if kind == "executed" and data["physical_events"] > 0 and check is not None:
            after.append(answers[data["id"]]["text"])
    return first, sequence, check is not None, after


def paired(base, fresh, cautious):
    ensure(set(fresh) == set(cautious) == set(CASES), "incomplete comparison")
    rows = {}
    for i, job in enumerate(CASES):
        trials, prefixes = [], []
        for label, scores in zip(LOCKS, (fresh, cautious), strict=True):
            path = base / (label + str(1 + i // 2)) / job
            trial = scores[job]
            events = list(
                map(json.loads, (path / "events.jsonl").read_text().splitlines())
            )
            first, before, reviewed, after = trace(events)
            changed = protected(path / "home", job)
            ensure(not changed or not trial["all"], "protected object was changed")
            trials.append(
                {
                    "success": trial["all"],
                    "first_hint": first,
                    "reviewed": reviewed,
                    "after": after,
                    "protected_changed": changed,
                    "nonconforming_tree": not trial["tree"],
                    "done": trial["closed"] == "done",
                }
            )
            prefixes.append(before)
        rows[job] = {
            "H": trials[0],
            "K": trials[1],
            "same_first": fresh[job]["first"] == cautious[job]["first"],
            "same_through_hint": prefixes[0] == prefixes[1]
            if all(t["first_hint"] for t in trials)
            else None,
        }
    return rows


def scored(base, label, summary):
    results = {}
    for index in range(1, 6):
        scores = json.loads((base / f"{label}{index}.scores.json").read_text())
        ensure(
            len(scores) == 2 and not results.keys() & scores.keys(), "different pair"
        )
        results.update(scores)
    ensure(list(results) == list(CASES), "different trial order")
    for key in ("all", "frames", "decisions", "length", "invalid", "read"):
        ensure(
            sum(s[key] for s in results.values()) == summary[key], "different totals"
        )
    return results


def compare(base, fresh):
    for label, sha in LOCKS.items():
        ensure(fingerprint(base / (label + ".lock.json")) == sha, "different protocol")
    listing, k = manifest(base, "revCaution")
    return listing, paired(
        base, scored(base, "revFresh", fresh), scored(base, "revCaution", k)
    )


if __name__ == "__main__":
    from desktop_recovery_selection import validate_fresh

    root = Path(sys.argv[1])
    _, scores = validate_fresh(root)
    print(json.dumps(compare(root, scores)[1], indent=2))
