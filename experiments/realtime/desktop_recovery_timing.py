"""Post-session timing from the first query with a visible error. No disk clock."""

import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_recovery import SIDES
from desktop_recovery_check import expected
from desktop_recovery_interference import review, schedule


def timeline(events, item, value):
    if not item["seen"]:
        return None
    view = item["first"]
    ask = [(t, p) for t, k, p in events if k == "ask"]
    start, req = ask[view["ask"] - 1]
    answer = {p["id"]: p for t, k, p in events if k == "result"}
    ensure(answer[req["id"]]["sha"] == view["sha"], "wrong visible error")
    sent = [
        (answer[v["id"]]["text"], v.get("last_press"))
        for t, k, v in events
        if k == "executed" and t >= start
    ]
    ensure([s for s, _ in sent] == item["later"], "wrong intervention history")
    saves = [t for key, t in sent if key.upper() == "KEY CTRL+S"]
    typed = [t for key, t in sent if key == "TYPE " + value]
    ensure(
        all(t is not None and t >= start for t in saves + typed), "missing key clock"
    )
    before = bool(saves and (not typed or min(saves) < min(typed)))
    matched = bool(item["corrected"] and typed)
    edit = min(typed) if matched else None
    persist = min((t for t in saves if edit is not None and t > edit), default=None)
    return {
        "retyped": matched,
        "save_before_retype": before,
        "edit_s": round(edit - start, 4) if edit is not None else None,
        "save_s": round(persist - start, 4) if persist is not None else None,
    }


def report(base):
    groups = {"F": {}, "J": {}}
    for tag, series, profile in schedule():
        _, rows = review(base, tag)
        for side in SIDES:
            scene, want = expected(series, side)
            log = base / tag / ("brief" + side) / "events.jsonl"
            events = list(map(json.loads, log.read_text().splitlines()))
            groups[profile][scene] = timeline(events, rows[scene], want)
    return groups


def summary(table):
    active = {name: item for name, item in table.items() if item}
    result = {
        "seen": len(active),
        "early": [name for name, i in active.items() if i["save_before_retype"]],
    }
    for key in ("edit_s", "save_s"):
        times = [r[key] for r in active.values() if r[key] is not None]
        result[key] = {
            "n": len(times),
            "median": statistics.median(times) if times else None,
        }
    return result


if __name__ == "__main__":
    for label, table in report(Path(sys.argv[1])).items():
        print(label, summary(table))
