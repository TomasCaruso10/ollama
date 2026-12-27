"""Retrospective paired baseline, kept separate from the primary held-out score."""

import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_evidence import build
from desktop_headroom import prefix, read
from desktop_recovery import REFERENCE, SIDES
from desktop_recovery_check import audit, expected
from desktop_recovery_view import locked, row
from desktop_showcase import verify_page

LOCK = "02bdfd7449770b2ad745a9a1a406846cdaed3e0ca2a5d3c56eb50ce541450df8"


def protocol(base):
    hold = locked(base)
    path = base / "reference.lock.json"
    ensure(fingerprint(path) == LOCK, "reference protocol changed")
    control = json.loads(path.read_text())
    ensure(
        control["compared"] == hold["mode"]
        and control["control"] == REFERENCE
        and control["binary"] == hold["binary"]
        and control["client"] == hold["client"]
        and control["freeze"] == hold["design"]
        and [p[1:] for p in control["pairs"]] == hold["run"],
        "mismatched control",
    )
    return control


def review_seconds(events):
    checks = [
        t for t, k, v in events if k == "reconsider" and v["review"][0] == "verify"
    ]
    ensure(events[-1][1] == "end" and len(checks) <= 1, "invalid review")
    return None if not checks else events[-1][0] - checks[0]


def side_stats(folder, item):
    facts, gestures, views = read(folder, 0)
    ensure(views[0] == item["first"], "initial JPEG disagrees")
    events = [
        json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()
    ]
    physical = [x for x in gestures if x[0] not in ("WAIT", "DONE")]
    data = {
        k: item[k]
        for k in (
            "all",
            "calculated",
            "made",
            "saved",
            "clean",
            "protected",
            "decisions",
            "seconds",
            "frames",
            "hash",
            "length",
            "closed",
        )
    }
    data.update(
        {
            "calls": facts["calls"],
            "tokens": facts["decoded"],
            "inputs": len(physical),
            "after_first_done_s": review_seconds(events),
        }
    )
    return data, physical


def summarize(items):
    reviews = [
        x["after_first_done_s"] for x in items if x["after_first_done_s"] is not None
    ]
    sums = {
        k: sum(x[k] for x in items)
        for k in (
            "all",
            "calculated",
            "made",
            "saved",
            "clean",
            "protected",
            "calls",
            "decisions",
            "frames",
            "tokens",
            "inputs",
            "length",
        )
    }
    return {
        **sums,
        "n": len(items),
        "median_seconds": statistics.median(x["seconds"] for x in items),
        "first_done_reviews": len(reviews),
        "median_after_first_done_s": statistics.median(reviews) if reviews else None,
    }


def compare(base):
    plan = protocol(base)
    from desktop_recovery_interrupted import incident, lost, separate

    event, _ = incident(base)
    omitted, _ = lost(base)
    rows = []
    manifest = []
    for ref, hold, series in plan["pairs"]:
        ensure(
            (base / ref / "design.json").read_bytes()
            == (base / hold / "design.json").read_bytes(),
            "design mismatch",
        )
        if ref == event["partial"]:
            a, sources = separate(base)
        elif ref == omitted["partial"]:
            a, sources = separate(base, closed_only=True)
        else:
            a = audit(base / ref)
            sources = dict.fromkeys(SIDES, ref)
        b = audit(base / hold)
        ensure(
            a["series"] == b["series"] == series
            and a["mode"] == plan["control"]
            and b["mode"] == plan["compared"],
            "mode or series mismatch",
        )
        for side in SIDES:
            if side not in sources:
                ensure(
                    ref == omitted["partial"]
                    and series == "cuatro"
                    and side == "left"
                    and expected(series, side)[0] == "Loma",
                    "unexpected missing comparison",
                )
                continue
            source = sources[side]
            entry = row(base, source, side, "Referencia previa", a)
            if source != ref:
                entry["why"] += (
                    " Registro aparte: el intento técnico previo se interrumpió antes de recibir una respuesta o enviar un gesto."
                )
            manifest.append(entry)
            left = a["items"][side]
            right = b["items"][side]
            u, i = side_stats(base / source / ("brief" + side), left)
            v, j = side_stats(base / hold / ("brief" + side), right)
            ensure(u["after_first_done_s"] is None, "control received a review")
            rows.append(
                {
                    "folder": expected(series, side)[0],
                    "first_same": left["first"] == right["first"],
                    "separate": source != ref,
                    "prefix": prefix(i, j),
                    "control": u,
                    "proof": v,
                }
            )
    ensure(
        len(rows) == len(manifest) == 9
        and len({r["folder"] for r in rows}) == 9
        and sum(r["separate"] for r in rows) == 1,
        "incomplete match",
    )
    return manifest, {
        "omitted": {"folder": "Loma", "actions_before_exit": omitted["executed"]},
        "same_initial": sum(p["first_same"] for p in rows),
        "without_restart": summarize([r["control"] for r in rows if not r["separate"]]),
        "control": summarize([r["control"] for r in rows]),
        "proof": summarize([r["proof"] for r in rows]),
        "pairs": rows,
    }


def run(base, *, export=False):
    manifest, stats = compare(base)
    name = "Jarvis-Referencia"
    path = base / (name + ".manifest.json")
    record = base / "comparison.json"
    page = base / (name + ".html")
    if export:
        for target, payload in ((path, manifest), (record, stats)):
            with target.open("x") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        build(path, page)
    ensure(
        json.loads(record.read_text()) == stats
        and json.loads(path.read_text()) == manifest,
        "changed scores",
    )
    print(verify_page(page.read_bytes(), len(manifest), records=(base, name)))
    print(json.dumps({k: v for k, v in stats.items() if k != "pairs"}, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]), export=sys.argv[2:] == ["export"])
