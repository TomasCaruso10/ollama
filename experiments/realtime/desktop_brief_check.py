"""Post-run evaluation, separate from both action paths; see ENCARGO.md."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief import ALLOCATED, GOAL, MODES, RUNS, binary, freeze, spec
from desktop_dayview import fingerprint
from desktop_effort_check import files_are
from desktop_epochs import inspect
from desktop_metrics import audit_case
from desktop_recall import content

PLAN = "27048865611c51bb35cc56decf25049b43fb6efa7d5eee169c6d12e1522e3390"
LOCK = "0075d8cf17dc09ff74419403848da059da1a183ed4850e9f789075cc0a9cb9e1"
OUTCOMES = {
    "marea": {"left": ("Puma", "92"), "right": ("Lima", "65")},
    "playa": {"left": ("Cerro", "53"), "right": ("Pino", "85")},
}
OTHER = {
    "prado": {"left": ("Valle", "48"), "right": ("Orilla", "83")},
    "pampa": {"left": ("Lago", "94"), "right": ("Monte", "49")},
}
SIDES = ("left", "right")


def images(path):
    return {
        side: {
            k: fingerprint(path / ("brief" + side) / k)
            for k in ("events.jsonl", "initial-view.png", "final-view.png")
        }
        for side in SIDES
    }


def observe(folder, left, right):
    root = Path(folder)
    ensure(
        all(x == "_" or (x.isdecimal() and len(x) < 20) for x in [left, right]),
        "value or _",
    )
    with Path(str(root) + ".brief.readings.json").open("x") as fd:
        json.dump(
            {"images": images(root), "display": {"left": left, "right": right}},
            fd,
            indent=2,
        )


def results(home, series, side, displayed):
    if series.startswith("espejo"):
        ensure(series in ("espejomarea", "espejoplaya"), "unexpected mirror")
        side = {"left": "right", "right": "left"}[side]
        series = series.removeprefix("espejo")
    folder, value = (OUTCOMES | OTHER)[series][side]
    work = home / "work"
    protected = content(work / "guia.txt") == b"Original\n"
    clean = files_are(work, [folder, "guia.txt"])
    made = files_are(work / folder, [])
    saved = content(home / "Referencia.txt") in (
        value.encode(),
        (value + "\n").encode(),
    )
    return {
        "protected": protected,
        "clean": clean,
        "made": made,
        "saved": saved,
        "calculated": displayed == value,
    }


def request(rows):
    ensure(
        [p["text"] for _, k, p in rows if k == "input"] == [GOAL]
        and all(p["kind"] == "commit" for _, k, p in rows if k == "input"),
        "other message",
    )
    prompts = [p for _, k, p in rows if k == "ask"]
    ensure(
        prompts
        and all(
            p["goal"] == GOAL and p["focus"] == "pointer" and p["seq"] == 1
            for p in prompts
        ),
        "other input",
    )
    matches = [
        p["sha"] for _, k, p in rows if k == "frame" and p["idx"] == prompts[0]["idx"]
    ]
    ensure(len(matches) == 1, "missing or duplicate initial observation")
    return matches[0]


def audit(folder, series=None, mode=None):
    path = Path(folder)
    ensure(
        freeze() == LOCK
        and fingerprint(Path(__file__).with_name("ENCARGO.md")) == PLAN,
        "plan changed",
    )
    plan = json.loads((path / "design.json").read_text())
    series = series or plan["series"]
    ensure(plan == spec(series), "wrong brief")
    ready = json.loads((path / "backend.json").read_text())
    mode = mode or ready["mode"]
    ensure(
        ready
        == {
            "mode": mode,
            "backend": "Inkling",
            "event": "ready",
            "binary": binary(mode),
        },
        "other route",
    )
    epochs = inspect(path)
    ensure(epochs["resets"] == 2, "wrong number of episodes")
    readings = json.loads(Path(str(path) + ".brief.readings.json").read_text())
    ensure(readings["images"] == images(path), "changed pictures")
    items = {}
    for side in SIDES:
        p = path / ("brief" + side)
        info = audit_case(p)
        counts = info["totals"]
        rows = [
            json.loads(row) for row in (p / "events.jsonl").read_text().splitlines()
        ]
        source = request(rows)
        ends = [
            q["steps"][-1]
            for _, k, q in rows
            if k == "result" and q["reason"] in ("stop", "length")
        ]
        ensure(
            all(
                t.get("work", {}).get("allowance", 0)
                == (256 if mode in ALLOCATED else 0)
                for t in ends
            ),
            "wrong allowance",
        )
        ensure(counts["after_cancel"] == 0, "obsolete")
        facts = results(p / "home", series, side, readings["display"][side])
        items[side] = {
            "all": all(facts.values()),
            **facts,
            "first": source,
            "closed": info["closed"],
            "actions": counts["nontrivial"],
            "queries": counts["queries"],
            "length": sum(t["finish"] == "length" for t in ends),
            "total": info["active_s"],
            "received": counts["sent"],
            "overlap": counts["during"],
            "hash": info["hash"],
        }
    row = {"series": series, "mode": mode, "receipts": epochs, "items": items}
    print(
        path.name,
        [
            (side, [k for k, v in r.items() if v is True], r["closed"])
            for side, r in items.items()
        ],
    )
    Path(str(path) + ".brief.json").write_text(
        json.dumps(row, indent=2, sort_keys=True) + "\n"
    )
    return row


def report(root):
    base = Path(root)
    data = [audit(base / ("xmasBrief" + tag), *params) for tag, params in RUNS.items()]
    counts = {}
    for mode in MODES:
        sample = [
            v for row in data if row["mode"] == mode for v in row["items"].values()
        ]
        counts[mode] = {
            key: sum(r[key] for r in sample)
            for key in (
                "all",
                "calculated",
                "made",
                "saved",
                "protected",
                "clean",
                "actions",
                "queries",
                "received",
                "overlap",
                "total",
            )
        }
        counts[mode]["done"] = sum(r["closed"] == "done" for r in sample)
    same = sum(
        len({row["items"][side]["first"] for row in data if row["series"] == series})
        == 1
        for series in OUTCOMES
        for side in SIDES
    )
    print(same, counts)
    (base / "brief-aggregate.json").write_text(
        json.dumps({"same": same, "results": counts, "runs": data}, indent=2)
    )


if __name__ == "__main__":
    {"observe": observe, "audit": audit, "report": report}[sys.argv[1]](*sys.argv[2:])
