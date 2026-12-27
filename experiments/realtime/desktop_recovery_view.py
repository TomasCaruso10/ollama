"""Offline presentations of the original, independently graded episodes."""

import hashlib
import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_recovery_check import audit, expected
from desktop_showcase import verify_page

CONFIG_HASH = "65d77eab71c1881b6e71fc22120970bf4a5b1198fb7b694b82d700779707a195"
COMPARE = (("I", "J", "left"), ("I", "J", "right"), ("H", "K", "right"))


def checkpoint(rows):
    count = 0
    for _, kind, p in rows:
        if kind == "reconsider":
            count += 1
            if p["review"][0] == "verify":
                return ["reconsider", count, "Primer DONE · revisar el guardado"]
    return ["end", 1, "Ver el estado final"]


def row(base, tag, side, chapter, data):
    item = data["items"][side]
    path = tag + "/brief" + side
    lines = (base / path / "events.jsonl").read_text().splitlines()
    events = [json.loads(line) for line in lines]
    folder, value = expected(data["series"], side)
    checks = [
        "Carpeta correcta y vacía" if item["made"] else "Carpeta incorrecta o ausente",
        "calculadora: "
        + (item["reading"] if item["reading"] != "_" else "sin cuenta confirmada"),
        "nota guardada: " + value
        if item["saved"]
        else "nota sin el resultado pedido en disco",
        "guía y directorio intactos salvo la carpeta"
        if item["clean"] and item["protected"]
        else "directorio o guía fuera de lo pedido",
    ]
    return {
        "path": path,
        "title": f"{folder} · {chapter}",
        "chapter": chapter,
        "status": "ok" if item["all"] else "fail",
        "why": "; ".join(checks)
        + f". {item['decisions']} decisiones en {item['seconds']:.1f} s.",
        "cue": checkpoint(events),
    }


def locked(base):
    raw = (base / "lock.json").read_bytes()
    ensure(hashlib.sha256(raw).hexdigest() == CONFIG_HASH, "configuration changed")
    cfg = json.loads(raw)
    for name, digest in cfg["files"].items():
        ensure(
            hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            == digest,
            "source drift: " + name,
        )
    return cfg


def selected(base, kind):
    if kind == "control":
        for a, b, side in COMPARE:
            for tag, chapter in (
                ("revTry" + a, "Revisión general"),
                ("revTry" + b, "Revisión de guardado"),
            ):
                data = audit(base / tag)
                yield row(base, tag, side, chapter, data)
    elif kind == "hold":
        cfg = locked(base)
        for tag, series in cfg["run"]:
            data = audit(base / tag)
            ensure(
                data["series"] == series and data["mode"] == cfg["mode"],
                "unplanned trial",
            )
            for side in ("left", "right"):
                yield row(base, tag, side, "Reserva · " + series, data)
    else:
        raise ValueError("control | hold")


def export(base, name, kind):
    base = Path(base)
    rows = list(selected(base, kind))
    manifest = base / (name + ".manifest.json")
    page = base / (name + ".html")
    with manifest.open("x") as fd:
        json.dump(rows, fd, ensure_ascii=False, indent=2)
    build(manifest, page)
    print(verify_page(page.read_bytes(), len(rows), records=(base, name)))


if __name__ == "__main__":
    export(*sys.argv[1:])
