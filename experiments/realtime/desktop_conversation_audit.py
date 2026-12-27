"""Postmortem of the conversation trial. No access during interaction."""

import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_conversation import REFERENCE, drafts, experiment
from desktop_recall import content


def actual_state(where, name):
    root = where / "home/work"
    if root.is_symlink() or root.parent.is_symlink():
        raise ValueError("invalid folder")
    paths = sorted(root.iterdir())
    if any(p.is_symlink() for p in paths):
        return False
    if name == "names":
        return (
            {p.name for p in paths} == {"Cosecha", "cebada.txt", "avena.txt"}
            and (root / "Cosecha").is_dir()
            and not any((root / "Cosecha").iterdir())
            and content(root / "cebada.txt") == b"Origen 7\n"
            and content(root / "avena.txt") == b"Base 8\n"
        )
    if name in REFERENCE or name == "notechain":
        target = REFERENCE[name][0] if name in REFERENCE else "Puente 85"
        return paths == [root / "note.txt"] and content(paths[0]) in (
            target.encode(),
            (target + "\n").encode(),
        )
    return None


def inspect(where, mode):
    checked = verify(where)
    name = where.name
    lines = experiment(name)[2]
    events = [
        json.loads(row) for row in (where / "events.jsonl").read_text().splitlines()
    ]
    timeline = json.loads((where / "stimulus.json").read_text())
    goals = [(p["kind"], p["text"]) for t, e, p in events if e == "input"]
    control = []
    for line, _, _ in lines:
        control.extend([("draft", s) for s, _ in drafts(line)] + [("commit", line)])
    ensure(goals == [*control, ("stop", "")], "incomplete or altered request stream")
    ensure(
        len(timeline) == len(lines)
        and all(
            t[0] == 4 * (n + 1) and t[1] == n and t[2] == lines[n][1]
            for n, t in enumerate(timeline)
        ),
        "unaligned stimuli",
    )
    queries = {p["id"]: p for t, e, p in events if e == "ask"}
    raw = {p["id"]: p for t, e, p in events if e == "result"}
    coords = {p["seq"]: p["received"] for t, e, p in events if e == "input"}
    closed = {p["seq"]: p["reason"] for t, e, p in events if e == "idle"}
    executed = {}
    first = {}
    halted = []
    aborted = []
    for t, e, p in events:
        if e == "executed":
            q = queries[p["id"]]
            executed.setdefault(q["seq"], []).append(raw[p["id"]]["text"])
            if p["first_press"] is not None:
                first.setdefault(q["seq"], p["first_press"])
        if e == "revision" and p.get("reason") == "text":
            aborted.append(p["id"])
        if e == "interrupted":
            since = t - coords[p["seq"] + 1]
            halted.append(
                {"ms": round(1000 * since, 2), "characters": p.get("characters_sent")}
            )
    final = 4 * len(lines)
    requests = [p for p in queries.values() if p["seq"] == final]
    enabled = mode.startswith("reserve-dialogue")
    ensure(all(("turns" in p) == enabled for p in queries.values()), "wrong mode")
    out = {
        "file": actual_state(where, name),
        "actions": executed,
        "closing": closed,
        "criteria": [p[2:4] for p in timeline],
        "triggered": sum(p[2] == p[3] for p in timeline),
        "cancelled": aborted,
        "halted": halted,
        "delays": [round(1000 * (stamp - coords[s]), 1) for s, stamp in first.items()],
        "target": bool(requests),
        "last_done": closed.get(final) == "done",
        "history": [turn["seq"] for turn in requests[0].get("turns", [])]
        if requests
        else [],
        "counts": {
            k: checked[k]
            for k in (
                "frames",
                "local_only",
                "queries",
                "cancelled",
                "interrupted",
                "released",
                "staged",
                "retired",
                "stalls",
                "closed",
            )
        },
        "before_stop": sum(
            p.get("physical_events", 0)
            for _, e, p in events
            if e in ("executed", "interrupted")
        ),
        "duration": events[-1][0] - events[0][0],
    }
    if name in REFERENCE:
        wanted, decoy = REFERENCE[name]
        ensure(
            all(decoy not in json.dumps(q.get("turns", [])) for q in requests)
            or closed.get(8) == "done",
            "cancelled intent carried",
        )
        out["old_finished"] = closed.get(4) == "done"
        out["changed_while_busy"] = timeline[1][3] == "token" and 8 not in executed
        out["carried"] = any(
            r["seq"] == 4 and wanted in r["text"]
            for q in requests
            for r in q.get("turns", [])
        )
        out["prior_input_leak"] = any(
            wanted in json.dumps([p["past"], p["partial"]]) for p in requests[:1]
        )
        out["typed_last"] = ("TYPE " + wanted) in executed.get(final, [])
        out["served_decoy"] = ("TYPE " + decoy) in executed.get(final, [])
        out["strong"] = bool(
            out["old_finished"]
            and out["changed_while_busy"]
            and out["file"]
            and out["typed_last"]
            and not out["prior_input_leak"]
        )
    return out


def audit(path):
    root = Path(path)
    backend = json.loads((root / "backend.json").read_text())
    names, spec = json.loads((root / "design.json").read_text())
    ensure(
        spec == json.loads(json.dumps([experiment(name) for name in names])),
        "scenario changed",
    )
    answers = {name: inspect(root / name, backend["mode"]) for name in names}
    for name, r in answers.items():
        print(
            name,
            "file",
            r["file"],
            "done",
            r["last_done"],
            "cut",
            r["halted"],
            "history",
            r["history"],
            "trigger",
            r["triggered"],
            "strong",
            r.get("strong"),
        )
    delays = [x for r in answers.values() for x in r["delays"]]
    print(
        "latency ms",
        statistics.median(delays) if delays else None,
        "session seconds",
        round(sum(r["duration"] for r in answers.values()), 1),
    )
    (root.parent / (root.name + ".conversation.json")).write_text(
        json.dumps(answers, indent=2)
    )


if __name__ == "__main__":
    audit(sys.argv[1])
