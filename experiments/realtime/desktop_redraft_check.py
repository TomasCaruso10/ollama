"""Check every speculative transition against the camera and text timeline.

Read-only, after close. Compare wall times only where a physical press was
actually observed, with the absent ones always included in the counts.
"""

import hashlib
import itertools
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_rearm import MAX_GAP, SETTLE, WINDOW
from desktop_recall import content, reference_pixels
from desktop_redraft import ACTIVE, HOLD, ORDER, design, seal
from desktop_subtle_check import saved_state

LOCK = "c287e4e9a76025cf6b37f40707c1443b004ce65b5ab63c486c1e28537a649939"
NATIVE = "55b7cd0a56c85f82bf652a0ed19a7f076eb3cc1aa325ea414ff0362aaf702211"


def check_slots(rows, enabled):
    frames = {}
    slots = {}
    history = []
    withdrawn = {}
    released = []
    retired = set()
    for t, k, p in rows:
        key = p.get("id")
        if k == "frame":
            frames[p["idx"]] = p
        if k == "reserve":
            idx = p["idx"]
            ensure(
                key not in slots
                and idx == max(frames)
                and p["sha"] == frames[idx]["sha"],
                "detached reservation",
            )
            if history:
                old = history[-1]
                ensure(
                    enabled
                    and len(history) == 1
                    and old in retired
                    and withdrawn[old][1] == "frame"
                    and p["seq"] == slots[old]["seq"]
                    and p["goal"] == slots[old]["goal"],
                    "not a renewal",
                )
                recent = []
                for i in range(idx, slots[old]["idx"], -1):
                    if i not in frames or frames[i]["sha"] != p["sha"]:
                        break
                    at = frames[i]["captured"]
                    if recent and recent[-1] - at > MAX_GAP:
                        break
                    recent.append(at)
                lost = withdrawn[old][0]
                ensure(
                    len(recent) >= 4
                    and recent[0] - recent[-1] >= SETTLE
                    and 0 < recent[0] - lost <= WINDOW,
                    "not settled",
                )
            slots[key] = p
            history.append(key)
        if k == "withdraw":
            ensure(key in slots and key not in withdrawn, "unknown withdrawal")
            withdrawn[key] = (t, p["reason"])
        if k == "retired":
            ensure(key in withdrawn and key not in retired, "unknown retirement")
            retired.add(key)
        if k == "ask" and "reserved_idx" in p:
            ensure(
                key in slots
                and key not in withdrawn
                and key not in released
                and p["reserved_idx"] == slots[key]["idx"]
                and p["goal"] == slots[key]["goal"]
                and all(
                    frames[j]["sha"] == slots[key]["sha"]
                    for j in range(p["reserved_idx"], p["idx"] + 1)
                ),
                "used old draft",
            )
            released.append(key)
    ensure(
        not retired.intersection(released) and set(slots) == retired.union(released),
        "unfinished preview",
    )
    return len(history), len(withdrawn), len(released)


def case(folder, schedule, enabled):
    kind, a, b, sequence = schedule
    report = verify(folder)
    raw = (folder / "events.jsonl").read_bytes()
    rows = [json.loads(l) for l in raw.splitlines()]
    slots, withdrawn, uses = check_slots(rows, enabled)
    swaps = json.loads((folder / "switches.json").read_text())
    ensure([s["page"] for s in swaps] == [p for dt, p in sequence], "page order")
    frames = [p for t, k, p in rows if k == "frame"]
    before = reference_pixels(folder, frames[0]["sha"])
    seen = [before]
    for i, s in enumerate(swaps):
        ensure(
            s["age"] >= sequence[i][0]
            and s["age"] < HOLD
            and 0 < s["before"] < len(frames),
            "bad exposure",
        )
        page = reference_pixels(folder, frames[s["before"]]["sha"])
        seen.append(page)
    changes = [p for t, k, p in rows if k == "input"]
    ensure(
        [(r["kind"], r["text"]) for r in changes]
        == [
            ("draft", ACTIVE + "x" if kind == "correct" else ACTIVE),
            ("stop", "") if kind == "stop" else ("commit", ACTIVE),
        ],
        "unplanned operator action",
    )
    entered = changes[1]["received"]
    ensure(entered - changes[0]["received"] >= HOLD - 0.01, "early commit")
    pre = [f for f in frames if f["captured"] < entered][-1]
    at = reference_pixels(folder, pre["sha"])
    visible = at == seen[-1] and all(m != n for m, n in itertools.pairwise(seen))
    if len(seen) > 2:
        visible = visible and seen[-1] == seen[0]
    presses = [
        p["first_press"]
        for t, k, p in rows
        if k in ("executed", "interrupted") and p.get("physical_events")
    ]
    commands = [(t, p) for t, k, p in rows if k == "execute"]
    ensure(
        (not presses or min(presses) >= entered)
        and all(t >= entered for t, p in commands)
        and not report["after_cancel"],
        "action before authorization",
    )
    if kind in ("correct", "stop"):
        ensure(not uses, "reused altered text")
    if kind == "stop":
        ensure(
            not commands
            and not presses
            and content(folder / "home/work/note.txt") == b"",
            "effect of unconfirmed input",
        )
    status = saved_state(folder / "home", {"before": a, "after": b})
    value = b if sequence and sequence[-1][1] == 1 else a
    written = content(folder / "home/work/note.txt")
    work = folder / "home/work"
    ok = (
        status["intact"]
        and not work.is_symlink()
        and {p.name for p in work.iterdir()} == {"note.txt"}
        and written in (value.encode(), (value + "\n").encode())
    )
    ensure(status["intact"], "reference altered")
    return {
        "kind": kind,
        "saved": ok,
        "written": written.decode("utf-8", "replace") if written is not None else None,
        "name": folder.name,
        "goal": value,
        "visible": visible,
        "screens": seen,
        "first": frames[0]["sha"],
        "last": pre["sha"],
        "frames": report["frames"],
        "slots": slots,
        "withdrawn": withdrawn,
        "released": uses,
        "latency_ms": round(1000 * (min(presses) - entered), 2) if presses else None,
        "action": commands[0][1]["op"] if commands else None,
        "gesture": [commands[0][1][n] for n in ("op", "args")] if commands else None,
        "end": rows[-1][-1]["reason"],
        "proof": hashlib.sha256(raw).hexdigest(),
    }


def read(root, key):
    base = root / ("xmasRedraft" + key)
    ensure(key in "ABCDEFGH" and len(key) == 1, "unregistered case")
    native = key in "EFGH"
    original = "ABCD"["EFGH".index(key)] if native else key
    mode = "reserve-minimal" if native else "reserve"
    spec = design(*ORDER[original], mode)
    ensure(
        seal(mode) == (NATIVE if native else LOCK)
        and json.loads((base / "design.json").read_text()) == spec,
        "plan changed",
    )
    ensure(
        json.loads((base / "backend.json").read_text())
        == {
            "backend": "Inkling",
            "binary": spec["binary"],
            "event": "ready",
            "mode": spec["mode"],
        },
        "wrong model",
    )
    return [
        case(base / f"draft{i}", item, spec["refresh"])
        for i, item in enumerate(spec["order"])
    ]


def compare(root, keys="ABCD"):
    root = Path(root)
    ensure(
        keys in ("ABCD", "AB", "CD", "EFGH", "EF", "GH"),
        "select complete matched groups",
    )
    records = {k: read(root, k) for k in keys}
    pairs = [
        pair
        for i, j in (("A", "B"), ("D", "C"), ("E", "F"), ("H", "G"))
        if i in keys
        for pair in zip(records[i], records[j], strict=True)
    ]
    print(
        "pairs",
        len(pairs),
        "identical full first and final JPEG",
        sum(a["first"] == b["first"] and a["last"] == b["last"] for a, b in pairs),
        "reference timeline",
        sum(
            a["screens"] == b["screens"] and a["visible"] and b["visible"]
            for a, b in pairs
        ),
    )
    for u in range(2):
        seq = [ab[u] for ab in pairs]
        totals = Counter()
        for row in seq:
            totals.update(
                {
                    n: row[n]
                    for n in (
                        "slots",
                        "withdrawn",
                        "released",
                        "saved",
                        "frames",
                        "visible",
                    )
                }
            )
        print("renew" if u else "once", dict(totals))
    for kind in ("still", "shift", "revert", "twice", "correct", "stop"):
        group = [(a, b) for a, b in pairs if a["kind"] == kind]
        clocks = [
            (a["latency_ms"], b["latency_ms"])
            for a, b in group
            if None not in (a["latency_ms"], b["latency_ms"])
        ]
        print(
            kind,
            len(group),
            "timed",
            len(clocks),
            "p50",
            tuple(round(statistics.median(x), 1) for x in zip(*clocks, strict=True))
            if clocks
            else None,
            "same first",
            sum(
                a["gesture"] is not None and a["gesture"] == b["gesture"]
                for a, b in group
            ),
            "released / saved",
            [
                (
                    sum(g[n]["released"] for g in group),
                    sum(g[n]["saved"] for g in group),
                )
                for n in range(2)
            ],
        )
    data = json.dumps(records, sort_keys=True, indent=2).encode()
    dst = root / ("redraft-" + hashlib.sha256(data).hexdigest()[:16] + ".json")
    if not dst.exists():
        with dst.open("xb") as f:
            f.write(data)
    ensure(dst.read_bytes() == data, "changed report")
    print(dst.name)


if __name__ == "__main__":
    compare(*sys.argv[1:])
