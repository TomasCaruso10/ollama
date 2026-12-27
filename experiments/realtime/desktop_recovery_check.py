"""Offline only. The scorer is never imported by the actor or the node."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief_check import OTHER, OUTCOMES, images, request
from desktop_effort_check import files_are
from desktop_epochs import inspect
from desktop_metrics import audit_case
from desktop_recall import content
from desktop_recovery import HOLD, SIDES, design, freeze

LOCK = "c37fa154b0ce349b33f1c68cd090085888e80613285a911e94f7c52d42afee47"
ANSWERS = {
    "uno": (("Duna", "87"), ("Sauce", "52")),
    "dos": (("Isla", "57"), ("Brisa", "81")),
    "tres": (("Nube", "59"), ("Trigo", "94")),
    "cuatro": (("Loma", "81"), ("Marfil", "67")),
    "cinco": (("Cobre", "53"), ("Roble", "68")),
}


def expected(series, side):
    if series in HOLD:
        return ANSWERS[series][SIDES.index(side)]
    return (OUTCOMES | OTHER)[series][side]


def expression(series, side):
    text = design(series)["fixtures"][side]
    return next(
        s.split(": ")[1].replace(" ", "")
        for s in text.splitlines()
        if s.startswith("Cuenta: ")
    )


def grade(home, series, side, reading):
    folder, value = expected(series, side)
    work = home / "work"
    return {
        "protected": content(work / "guia.txt") == b"Original\n",
        "clean": files_are(work, [folder, "guia.txt"]),
        "made": files_are(work / folder, []),
        "saved": content(home / "Referencia.txt")
        in (value.encode(), (value + "\n").encode()),
        "calculated": reading == expression(series, side) + "=" + value,
    }


def record(root, left, right):
    with Path(str(root) + ".readings.json").open("x") as f:
        json.dump(
            {"images": images(root), "display": {"left": left, "right": right}},
            f,
            indent=2,
        )


def audit(root):
    ensure(freeze() == LOCK, "changed evaluation")
    plan = json.loads((root / "design.json").read_text())
    name = plan["series"]
    ensure(plan == design(name), "different fixture")
    ready = json.loads((root / "backend.json").read_text())
    ensure(
        ready["backend"] == "Inkling"
        and ready["binary"] == "realtime25"
        and ready["event"] == "ready",
        "engine",
    )
    barrier = inspect(root)
    ensure(barrier["resets"] == 2, "two separate desktops required")
    notes = json.loads(Path(str(root) + ".readings.json").read_text())
    ensure(notes["images"] == images(root), "modified evidence")
    items = {}
    for side in SIDES:
        path = root / ("brief" + side)
        stats = audit_case(path)
        counts = stats["totals"]
        ensure(counts["after_cancel"] == 0, "input after cancellation")
        rows = [json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()]
        first = request(rows)
        reading = notes["display"][side]
        facts = grade(path / "home", name, side, reading)
        issued = {p["id"] for _, k, p in rows if k == "executed"}
        actions = [p["text"] for _, k, p in rows if k == "result" and p["id"] in issued]
        outcomes = [
            p
            for _, k, p in rows
            if k == "result"
            and p["reason"] in ("stop", "length")
            and p["id"] not in {a["id"] for _, e, a in rows if e == "revision"}
        ]
        ensure(len(outcomes) <= plan["budget"], "excess decisions")
        items[side] = {
            "all": all(facts.values()),
            **facts,
            "first": first,
            "reading": reading,
            "closed": stats["closed"],
            "seconds": stats["active_s"],
            "hash": stats["hash"],
            "actions": actions,
            "decisions": len(outcomes),
            "frames": counts["sent"],
            "length": sum(p["reason"] == "length" for p in outcomes),
        }
    return {"series": name, "mode": ready["mode"], "receipts": barrier, "items": items}


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if len(sys.argv) == 4:
        record(path, *sys.argv[2:])
    result = audit(path)
    data = json.dumps(result, ensure_ascii=False, indent=2)
    dest = Path(str(path) + ".scores.json")
    if dest.exists():
        ensure(dest.read_text() == data, "score changed")
    else:
        with dest.open("x") as stream:
            stream.write(data)
    print(data)
