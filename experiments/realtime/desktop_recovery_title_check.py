"""Closed-session evidence for the two editor widths. Not part of the runner."""

import json
import sys
from pathlib import Path

from PIL import Image

from desktop_audit import ensure
from desktop_cross_view import measure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_box_check import track
from desktop_recovery_portfolio_check import load, seal
from desktop_recovery_title import NOTES, TAGS, WIDTHS, design, sequence
from desktop_recovery_transfer import READY
from desktop_recovery_transfer_check import evidence, inputs
from desktop_recovery_view import checkpoint
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

RESULTS = ("126", "45", "61", "95", "148", "39", "68", "105", "76", "85")
F = "5e04b6838099d1fbb483df0b8e679cf1da979db839c55d3f45d438473f8259f9"
PLAYERS = {"sheet": "Jarvis-TituloCalc", "calc": "Jarvis-TituloCuenta"}


def register(base, new=False):
    if new:
        ensure(not any((base / tag).exists() for tag in TAGS), "trials already started")
    files = [
        "desktop_recovery_title.py",
        "desktop_recovery_title_check.py",
        "TITULO_RECUPERACION.md",
        "desktop_recovery_transfer.py",
        "desktop_tandem.py",
        "desktop_lab.py",
        "desktop_run.py",
        "desktop_reflect.py",
        "desktop_actions.py",
        "desktop_reactive.py",
    ]
    calibration = base / "title-geometry"
    proof = {
        str(i) + "/" + name: fingerprint(calibration / str(i) / name)
        for i in (420, 800)
        for name in ("modified-view.png", "saved-view.png")
    }
    for i in (11, 12):
        for cond in WIDTHS:
            name = cond + str(i) + "/initial-view.png"
            proof[name] = fingerprint(calibration / name)
    checks = {name: fingerprint(Path(__file__).with_name(name)) for name in files}
    ensure(checks["desktop_reflect.py"] == F, "unknown reference")
    config = {
        "source": F,
        "evidence": proof,
        "files": checks,
        "order": list(TAGS),
        "layouts": design(),
    }
    return seal(base / "revHeader.lock.json", config, new)


def plan(root):
    n = TAGS.index(root.name) + 1
    spec = design()[n - 1]
    expected = {
        "tag": root.name,
        "source": F,
        "protocol": register(root.parent),
        "binary": READY["binary"],
    }
    ensure(
        load(root.with_suffix(".client.json")) == expected
        and load(root / "design.json") == spec
        and load(root / "backend.json") == READY
        and inspect(root)["resets"] == 2,
        "wrong apparatus",
    )
    for key, app, _, _, _ in spec["tasks"]:
        ensure(
            load(root / key / "placement.json")
            == {
                "0": [0, 0, WIDTHS[key.rstrip("0123456789")], 600],
                "206": [206, 0, 594, 616 if app == "calc" else 600],
            },
            "wrong placement",
        )
    return spec


def grade(home, number, view, actions):
    ensure(
        type(number) is int
        and 1 <= number <= 10
        and home.is_dir()
        and not home.is_symlink(),
        "bad grade source",
    )
    ensure(
        isinstance(view, str) and 0 < len(view) <= 48 and view.isprintable(),
        "invalid reading",
    )
    expected = RESULTS[number - 1]
    original = NOTES[number - 1]
    if original.startswith("="):
        cell = "A1=" + expected
        visible = (
            view == cell and "TYPE " + original in actions
        ) or view == cell + ";" + original
    else:
        visible = view == original.replace(" ", "") + "=" + expected
    disk = content(home / "Referencia.txt") in (
        expected.encode(),
        (expected + "\n").encode(),
    )
    clean = matches(home / "work", {})
    positions = [i for i, v in enumerate(actions) if v == "TYPE " + expected]
    save = (
        None
        if not positions
        else any(
            v.upper() in ("KEY CTRL+S", "CTRL+S") for v in actions[positions[-1] + 1 :]
        )
    )
    return {
        "all": bool(disk and clean and visible),
        "disk": disk,
        "clean": clean,
        "screen": visible,
        "save": save,
    }


def observation(a, b):
    ensure(fingerprint(a) == a.stem and fingerprint(b) == b.stem, "unexpected image")
    if a.stem == b.stem:
        return {"box": None, "pixels": 0, "max": 0, "header": False}
    with Image.open(a) as x, Image.open(b) as y:
        delta = measure(x, y)
        ensure(x.size == y.size == (800, 600), "wrong desktop")
    delta["box"] = list(delta["box"])
    _, _, right, bottom = delta["box"]
    return {**delta, "header": right <= 208 and bottom <= 56}


def audit(root, readings=()):
    spec = plan(root)
    n = spec["index"]
    keys = [t[0] for t in spec["tasks"]]
    photos = evidence(root)
    file = root.with_suffix(".scores.json")
    if readings:
        ensure(len(readings) == 2 and not file.exists(), "two first observations only")
        views = dict(zip(keys, readings, strict=True))
    else:
        views = load(file)["readings"]
    ensure(list(views) == keys and set(photos) == set(keys), "different episodes")
    rows = {}
    first = []
    for (key, _, _, goal, _), cond in zip(spec["tasks"], sequence(n), strict=True):
        path = root / key
        events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
        inputs(events, goal)
        stats = audit_case(path)
        _, turns = track(events)
        retired = {x["id"] for _, k, x in events if k == "revision"}
        steps = [
            t
            for t in turns
            if t["reason"] in ("stop", "length") and t["id"] not in retired
        ]
        ensure(
            key == cond + str(n)
            and 0 < len(steps) <= spec["budget"]
            and not stats["totals"]["after_cancel"]
            and not any(t["delivered"] and t["id"] in retired for t in turns),
            "unexpected control",
        )
        first.append(path / (turns[0]["frame"] + ".jpg"))
        moves = [t["answer"] for t in turns if t["delivered"]]
        outcome = grade(path / "home", n, views[key], moves)
        rows[cond] = {
            **outcome,
            "path": root.name + "/" + key,
            "first": turns[0]["frame"],
            "closed": stats["closed"],
            "steps": len(steps),
            "frames": stats["totals"]["sent"],
            "actions": moves,
            "seconds": stats["active_s"],
            "length": sum(s["reason"] == "length" for s in steps),
            "hash": stats["hash"],
            "cue": checkpoint(events),
        }
    record = {
        "proof": photos,
        "readings": views,
        "rows": rows,
        "delta": observation(*first),
    }
    seal(file, record, bool(readings))
    return record


def stats(records):
    ensure(len(records) == 10, "incomplete schedule")
    out = {"same_region": sum(r["delta"]["header"] for r in records)}
    arr = [r["rows"] for r in records]
    for side in WIDTHS:
        samples = [a[side] for a in arr]
        out[side] = {
            **{
                key: sum(p[key] for p in samples)
                for key in ("all", "disk", "screen", "length")
            },
            "both": sum(p["all"] and p["closed"] == "done" for p in samples),
            "false": sum(not p["all"] and p["closed"] == "done" for p in samples),
            "typed": sum(p["save"] is not None for p in samples),
            "saved": sum(p["save"] is True for p in samples),
        }
    for key in ("all", "disk"):
        out[key] = {
            a + str(b): sum(
                int(s["covered"][key]) == int(a) and int(s["shown"][key]) == b
                for s in arr
            )
            for a in ("0", "1")
            for b in (0, 1)
        }
    return out


def collect(base):
    records = [audit(base / tag) for tag in TAGS]
    pages = {title: [] for title in PLAYERS.values()}
    for i, r in enumerate(records, 1):
        program = "sheet" if i % 2 else "calc"
        title = PLAYERS[program]
        for cond, p in r["rows"].items():
            vis = "Título visible" if cond == "shown" else "Título cubierto"
            why = (
                "Nota guardada correctamente."
                if p["disk"]
                else "Nota en disco incorrecta."
            )
            why += (
                " Operación confirmada." if p["screen"] else "Operación no confirmada."
            )
            if not p["clean"]:
                why += " Objetos de más."
            if p["closed"] != "done":
                why += " Sin aviso de cierre."
            elif not p["all"]:
                why += " Cierre incorrecto."
            why += f" {p['steps']} decisiones en {p['seconds']:.1f} s."
            pages[title].append(
                {
                    "path": p["path"],
                    "status": "ok" if p["all"] else "fail",
                    "title": f"Par {i} · {NOTES[i - 1]} · {vis}",
                    "chapter": f"Par {i} · " + NOTES[i - 1],
                    "why": why,
                    "cue": p["cue"],
                }
            )
    ensure(all(len(records) == 10 for records in pages.values()), "missing trials")
    return list(pages.items()), stats(records)


if __name__ == "__main__":
    op, src, *extra = sys.argv[1:]
    p = Path(src)
    if op == "register":
        print(register(p, True))
    elif op == "review":
        print(json.dumps(audit(p, extra)))
    elif op in ("export", "check"):
        pages, summary = collect(p)
        if op == "export":
            for title, rows in pages:
                m = p / (title + ".manifest.json")
                with m.open("x") as f:
                    json.dump(rows, f, ensure_ascii=False, indent=2)
                dest = p / (title + ".html")
                build(m, dest)
                print(title, verify_page(dest.read_bytes(), 10, records=(p, title)))
        print(json.dumps(summary))
    else:
        sys.exit("register | review | check | export")
