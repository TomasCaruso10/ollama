"""Compact subset of the verified full release. Replays use original recordings."""

import json
import sys
import zipfile
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build, highlights
from desktop_recovery_delivery import INDEX, REEL, inspect
from desktop_recovery_ledger import FILE, READINGS
from desktop_showcase import SUMS, digest, sums, verify_page, zipped

TITLE = "Jarvis-Tres"
SELECT = (
    (
        "Diez",
        "revHold3/briefright",
        "ok",
        "reconsider",
        1,
        26,
        "DONE",
        "01 · Antes de guardar",
        "Revisar el primer cierre",
    ),
    (
        "Foco",
        "revFocus3/job06",
        "ok",
        "execute",
        11,
        23,
        "TYPE sur66.txt",
        "02 · Rectificación",
        "El nombre va al buscador",
    ),
    (
        "Nuevas",
        "revFresh2/job04",
        "fail",
        "execute",
        2,
        18,
        "DRAG 318 130 502 130",
        "03 · Un gesto de más",
        "Segundo arrastre",
    ),
)
SMALL = (
    REEL,
    "Jarvis-Cruce.html",
    "Jarvis-Cierre.html",
    "Jarvis-Rectificacion.html",
    "Jarvis-Caja.html",
    "Jarvis-Diagnostico.html",
    "Informe-Jarvis.md",
    FILE,
    READINGS,
)


def bookmarks(base):
    selected = []
    for group, key, status, kind, ordinal, ident, literal, label, cue in SELECT:
        manifest = json.loads(
            (base / ("Jarvis-" + group + ".manifest.json")).read_text()
        )
        (row,) = [x for x in manifest if x["path"] == key]
        ensure(row["status"] == status, "changed grade")
        log = list(
            map(json.loads, (base / key / "events.jsonl").read_text().splitlines())
        )
        event = [v for _, k, v in log if k == kind][ordinal - 1]
        (result,) = [v for _, k, v in log if k == "result" and v["id"] == ident]
        ensure(
            event["id"] == ident
            and result["text"] == literal
            and result["reason"] == "stop",
            "wrong bookmark",
        )
        if kind == "execute":
            ensure(
                any(
                    k == "executed" and v["id"] == ident and v["physical_events"] > 0
                    for _, k, v in log
                ),
                "gesture not delivered",
            )
        else:
            ensure(event["review"][0] == "verify", "wrong reconsideration")
        record = {**row, "chapter": label, "cue": [kind, ordinal, cue]}
        highlights(record, log)
        selected.append(record)
    return selected


def page(base, new=False):
    m = base / (TITLE + ".manifest.json")
    dest = base / (TITLE + ".html")
    rows = bookmarks(base)
    if new:
        with m.open("x") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)
        build(m, dest)
    ensure(json.loads(m.read_text()) == rows, "different clips")
    raw = dest.read_bytes()
    print(TITLE, verify_page(raw, len(rows), records=(base, TITLE)))
    return raw


def index(full):
    cut = '<article style="margin-bottom:1.1rem">'
    lead, sep, _ = full.decode().partition(cut)
    ensure(
        sep and lead.endswith("</section>\n") and lead.count("href=") == 3,
        "different cover",
    )
    lead = lead.replace("LABORATORIO LOCAL", "EDICIÓN ESENCIAL")
    return (lead + Path(__file__).with_suffix(".html").read_text()).encode()


def assemble(base):
    with zipfile.ZipFile(base / "Jarvis-Recuperacion.zip") as f:
        ensure(
            len(set(f.namelist())) == len(f.namelist()) and f.testzip() is None,
            "archive",
        )
        full = {k: f.read(k) for k in f.namelist() if k != SUMS}
        ensure(sums(full) == f.read(SUMS), "invalid release")
    selected = {k: full[k] for k in SMALL}
    selected[INDEX] = index(full[INDEX])
    selected[TITLE + ".html"] = page(base)
    return selected


if __name__ == "__main__":
    root = Path(sys.argv[1])
    mode = sys.argv[2:]
    if mode == ["player"]:
        page(root, True)
    elif mode == ["preview"]:
        (root / "preview-essential.html").write_bytes(
            index((root / "preview.html").read_bytes())
        )
    elif mode in ([], ["build"]):
        dest = root / "Jarvis-Esencial.zip"
        entries = assemble(root)
        if mode:
            data = zipped(entries)
            inspect(data, entries)
            with dest.open("xb") as f:
                f.write(data)
        data = dest.read_bytes()
        inspect(data, entries)
        print(len(data), digest(data))
    else:
        sys.exit("PATH [player|preview|build]")
