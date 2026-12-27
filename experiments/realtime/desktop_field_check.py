"""Offline state scoring. The four in-window readings are human-visible evidence.

Pass the final calculator value, B2, B3 and the literal yes/no answer to
"both cells confirmed, no extra data visible?" after looking at the *closed*
session's PNGs. A cropped, missing or ambiguous value is not a pass.
"""

import json
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_field import TASKS, design, freeze
from desktop_recall import content

LOCK = {
    "river": "bdc4e01990a3362ac41fa3dc549f3e6aa79785abc17f1e3f25dbdf88d72fcef0",
    "hill": "376e70a28fb9fbaf15826aa7f8791905bf53809e21a2a7b98fdddf1909be3b71",
    "grove": "6ca2347a4b1313f007740a76214579fed7f06955146d9f952eed87e8b7422057",
}
EXPECT = {
    "river": (
        "4286",
        "mapa.txt",
        "ruta.txt",
        "136",
        "53",
        "26",
        "Guia 405 | Sur | lote 52",
    ),
    "hill": (
        "5719",
        "mesa.txt",
        "banco.txt",
        "161",
        "74",
        "31",
        "Guia 731 | Oeste | lote 29",
    ),
    "grove": (
        "2956",
        "muelle.txt",
        "orilla.txt",
        "114",
        "42",
        "83",
        "Guia 823 | Costa | lote 61",
    ),
}


def signs(root):
    return {
        k: {
            f: fingerprint(root / k / f)
            for f in ["events.jsonl", "initial.png", "final.png"]
        }
        for k in TASKS
    }


def observe(path, calculator, north, south, confirmed):
    root = Path(path)
    ensure(
        confirmed in ("yes", "no")
        and all(v and len(v) <= 60 for v in (calculator, north, south)),
        "readings",
    )
    values = {
        "signatures": signs(root),
        "calculator": calculator,
        "cells": [north, south],
        "confirmed": confirmed == "yes",
    }
    with Path(str(root) + ".field-readings.json").open("x") as out:
        json.dump(values, out, indent=2, sort_keys=True)


def state(home, series, name, inputs):
    code, m, n, total, a, b, note = EXPECT[series]
    work = home / "work"
    ensure(
        not home.is_symlink() and not work.is_symlink() and work.is_dir(),
        "unexpected guest",
    )
    names = {p.name for p in work.iterdir()}
    ref = design(series)["cases"][name][2]
    intact = ref is None or content(home / "Referencia.txt") == ref.encode()
    if name == "ticket" or name == "sign":
        answer = code if name == "ticket" else note
        ok = names == {"note.txt"} and content(work / "note.txt") in (
            answer.encode(),
            (answer + "\n").encode(),
        )
    elif name == "parcel":
        folder = work / "Entrada"
        ok = (
            names == {n, "Entrada"}
            and folder.is_dir()
            and not folder.is_symlink()
            and {p.name for p in folder.iterdir()} == {m}
            and content(folder / m) == b"Dos hojas\n"
            and content(work / n) == b"Una hoja\n"
        )
    elif name == "rows":
        ok = not names and inputs["cells"] == [a, b] and inputs["confirmed"] is True
    elif name == "total":
        ok = not names and inputs["calculator"] == total
    else:
        raise ValueError("unknown case")
    return {"pass": bool(ok and intact), "unchanged_source": intact}


def audit(path):
    root = Path(path)
    spec = json.loads((root / "design.json").read_text())
    series = spec["series"]
    ensure(freeze(series) == LOCK[series] and spec == design(series), "changed task")
    receipts = inspect(root)
    readings = json.loads(Path(str(root) + ".field-readings.json").read_text())
    ensure(signs(root) == readings["signatures"], "changed evidence")
    results = {}
    for name in TASKS:
        folder = root / name
        report = verify(folder)
        raw = [
            json.loads(line)
            for line in (folder / "events.jsonl").read_text().splitlines()
        ]
        queries = [p for _, k, p in raw if k == "ask"]
        ensure(
            queries
            and all(p["goal"] == TASKS[name] for p in queries)
            and [(p["kind"], p["text"]) for _, k, p in raw if k == "input"]
            == [("commit", TASKS[name])],
            "another instruction",
        )
        first = queries[0]["idx"]
        origin = next(p["sha"] for _, k, p in raw if k == "frame" and p["idx"] == first)
        record = state(folder / "home", series, name, readings)
        ensure(report["after_cancel"] == 0, "withdrew late")
        results[name] = record | {
            "first": origin,
            "frames": report["frames"],
            "closed": report["closed"],
            "events": report["executed"],
            "cancelled": report["cancelled"],
            "queries": report["queries"],
            "limit": sum(
                k == "result" and p.get("reason") == "length" for _, k, p in raw
            ),
        }
    total = sum(r["pass"] for r in results.values())
    body = {"epochs": receipts, "series": series, "score": total, "cases": results}
    Path(str(root) + ".field.json").write_text(json.dumps(body, indent=2) + "\n")
    print(
        root.name,
        series,
        total,
        [(k, d["pass"], d["closed"]) for k, d in results.items()],
    )
    return body


if __name__ == "__main__":
    {"observe": observe, "audit": audit}[sys.argv[1]](*sys.argv[2:])
