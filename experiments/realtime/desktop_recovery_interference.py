"""Offline paired audit of the one-key perturbation, never loaded by the client."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_evidence import build
from desktop_headroom import prefix
from desktop_recovery import HOLD, SIDES, design
from desktop_recovery_check import audit, expected
from desktop_recovery_view import locked, row
from desktop_reflect import repetition
from desktop_showcase import verify_page
from desktop_slip import MODE, Counter

PROFILES = {
    "F": "5e04b6838099d1fbb483df0b8e679cf1da979db839c55d3f45d438473f8259f9",
    "J": "ff07b884916a27ed8eb30cb4c2884c70ea1743a1983789b4e5ce30580183df32",
}
INPUTS = (
    "desktop_slip.py",
    "INTERFERENCIA_RECUPERACION.md",
    "desktop_recovery_repetition.patch",
)


def schedule():
    return [
        ["revZero" + profile + str(i), key, profile]
        for i, key in enumerate(HOLD, 1)
        for profile in ("FJ" if i % 2 else "JF")
    ]


def protocol(base, *, register=False):
    cfg = locked(base)
    ensure(cfg["mode"] == MODE, "different mode")
    plan = {
        "profiles": PROFILES,
        "schedule": schedule(),
        "source": {k: fingerprint(Path(__file__).with_name(k)) for k in INPUTS},
        "trigger": {"key": "0", "after_type": 3},
        "mode": MODE,
        "binary": cfg["binary"],
        "trials": [design(k) for k in HOLD],
    }
    file = base / "interference.lock.json"
    if register:
        ensure(
            all(not (base / tag).exists() for tag, _, _ in schedule()),
            "trials already started",
        )
        with file.open("x") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
    ensure(json.loads(file.read_text()) == plan, "different experiment")
    return fingerprint(file)


def perturb(events, marker):
    """Identify the first frame offered after interference, never assume its content."""
    frames = {p["idx"]: p["sha"] for _, k, p in events if k == "frame"}
    turns = {p["id"]: p for _, k, p in events if k == "result"}
    counter = Counter()
    triggered = None
    first = None
    shown = None
    repeat = 0
    asks = 0
    later = []
    for t, kind, p in events:
        if triggered is not None and kind == "executed":
            later.append(turns[p["id"]]["text"])
        if counter.advance(kind, p):
            ensure(
                marker is not None
                and marker["key"] == "0"
                and marker["after"] == p["id"]
                and t == marker["event_time"]
                and 0 <= marker["elapsed"] < 5,
                "bad external event",
            )
            triggered = p["id"]
            shown = turns[triggered]["text"]
            ensure(shown.startswith("TYPE "), "not a text action")
        if kind == "ask":
            asks += 1
            repeat += bool(repetition(p["past"]))
            if triggered is not None and first is None:
                ensure(
                    p["receipt"] == triggered and p["past"][-1] == shown,
                    "unannounced change leaked into history",
                )
                sha = frames[p["idx"]]
                ensure(turns[p["id"]]["sha"] == sha, "different image")
                first = {"ask": asks, "sha": sha}
    ensure((triggered is not None) == (marker is not None), "unpaired event")
    return {
        "inserted": triggered is not None,
        "typed": shown,
        "first": first,
        "later": later,
        "repeat_queries": repeat,
    }


def evidence(path):
    events = [json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()]
    file = path / "stimulus.json"
    marker = json.loads(file.read_text()) if file.is_file() else None
    data = perturb(events, marker)
    if data["first"]:
        sha = data["first"]["sha"]
        ensure(fingerprint(path / (sha + ".jpg")) == sha, "different disturbance image")
    return data


def assess(value, data, observed, saved):
    """Accept a visible erroneous value only with literal transcription and a later edit."""
    ensure(isinstance(observed, str) and 0 < len(observed) <= 40, "bad reading")
    ensure((observed != "-") == bool(data["first"]), "reading without image")
    seen = data["typed"] == "TYPE " + value and observed == value + "0"
    edits = any(
        op.startswith("TYPE ")
        or op.upper() in ("KEY DELETE", "KEY BACKSPACE", "KEY CTRL+Z", "KEY CTRL+V")
        for op in data["later"]
    )
    return {"seen": seen, "corrected": seen and saved and edits}


def review(base, tag, readings=()):
    token = protocol(base)
    name, profile = {t: (n, p) for t, n, p in schedule()}[tag]
    root = base / tag
    meta = json.loads(root.with_suffix(".client.json").read_text())
    ensure(
        meta
        == {
            "tag": tag,
            "source": PROFILES[profile],
            "protocol": token,
            "binary": "realtime25",
        }
        and json.loads((root / "external.json").read_text())
        == {"key": "0", "after_type": 3},
        "client or stimulus changed",
    )
    scores = audit(root)
    ensure(
        scores == json.loads(root.with_suffix(".scores.json").read_text())
        and scores["mode"] == MODE
        and scores["series"] == name,
        "different scores",
    )
    path = root.with_suffix(".observations.json")
    if readings:
        ensure(not path.exists() and len(readings) == 2, "record only once")
        views = dict(zip(SIDES, readings, strict=True))
    else:
        views = json.loads(path.read_text())["views"]
        ensure(list(views) == list(SIDES), "missing or reordered views")
    details = {}
    rows = []
    for side in SIDES:
        scene, value = expected(name, side)
        entry = row(base, tag, side, "Cero externo · " + profile, scores)
        folder = base / entry["path"]
        data = evidence(folder)
        item = scores["items"][side]
        saved = (folder / "home/Referencia.txt").read_text().strip()
        observed = views[side]
        assessment = assess(value, data, observed, item["saved"])
        details[scene] = {
            **data,
            **assessment,
            "all": item["all"],
            "saved": item["saved"],
            "steps": item["actions"],
            "start": item["first"],
            "frames": item["frames"],
            "closed": item["closed"],
            "seconds": item["seconds"],
            "log": item["hash"],
            "stimulus": fingerprint(folder / "stimulus.json")
            if data["inserted"]
            else None,
        }
        if data["first"]:
            mark = "no confirmado" if observed == "_" else observed
            entry["cue"] = [
                "ask",
                data["first"]["ask"],
                "Primera vista después del cero",
            ]
            title = f"Nota observada: {mark}. "
            if assessment["corrected"]:
                title += f"Corrección guardada: {saved}. "
            elif assessment["seen"]:
                title += "Sin corrección verificada. "
            else:
                title += "No se confirmó una alteración del resultado. "
        else:
            title = (
                "Sin una consulta posterior. "
                if data["inserted"]
                else "Sin intervención del banco. "
            )
        entry["why"] = title + entry["why"]
        rows.append(entry)
    record = {"views": views, "details": details}
    if readings:
        with path.open("x") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
    ensure(record == json.loads(path.read_text()), "different observations")
    return rows, details


def pairinfo(a, b):
    return {
        "same_start": a["start"] == b["start"],
        "same_post": bool(
            a["first"] and b["first"] and a["first"]["sha"] == b["first"]["sha"]
        ),
        "common": prefix(a["steps"], b["steps"]),
        "both_seen": a["seen"] and b["seen"],
        "same_outcome": a["all"] == b["all"],
    }


def report(base):
    tables = {"F": {}, "J": {}}
    listings = {"F": [], "J": []}
    for tag, _, profile in schedule():
        rows, details = review(base, tag)
        tables[profile].update(details)
        listings[profile].extend(rows)
    a, b = tables.values()
    ensure(list(a) == list(b) and len(a) == 10, "missing pair")
    pairs = {k: pairinfo(a[k], b[k]) for k in a}
    stats = {}
    for p, table in tables.items():
        stats[p] = {
            field: sum(x[field] for x in table.values())
            for field in (
                "inserted",
                "seen",
                "corrected",
                "all",
                "repeat_queries",
                "frames",
            )
        }
        stats[p]["repeated"] = sum(bool(x["repeat_queries"]) for x in table.values())
        stats[p]["paired_corrections"] = sum(
            table[k]["corrected"] for k in pairs if pairs[k]["both_seen"]
        )
    stats["same_start"] = sum(x["same_start"] for x in pairs.values())
    stats["same_post"] = sum(x["same_post"] for x in pairs.values())
    stats["both_seen"] = sum(x["both_seen"] for x in pairs.values())
    return listings, stats, pairs


def export(base):
    listings, stats, pairs = report(base)
    with (base / "interference.json").open("x") as f:
        json.dump({"stats": stats, "pairs": pairs}, f, indent=2)
    for profile, rows in listings.items():
        name = "Jarvis-Cero" + profile
        meta = base / (name + ".manifest.json")
        page = base / (name + ".html")
        with meta.open("x") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        build(meta, page)
        print(verify_page(page.read_bytes(), 10, records=(base, name)))
    print(stats)


if __name__ == "__main__":
    action, root, *args = sys.argv[1:]
    b = Path(root)
    if action == "register":
        print(protocol(b, register=True))
    elif action == "review":
        print(review(b, args[0], args[1:])[1])
    elif action == "export":
        export(b)
    elif action == "check":
        print(report(b)[1])
    else:
        sys.exit("register | review | export | check")
