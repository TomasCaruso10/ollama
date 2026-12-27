"""Post-run scoring and offline export. This module is not loaded by the runner."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_transfer import CASES, PAIRS, READY, freeze, plan
from desktop_recovery_view import checkpoint, locked
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

LOCK = "3c2c00a07e45cd97b236d06af55488ccdeaaadaf98f1bcb75444f6123eee3169"
# title, exact new note (None = preserve original), screen (- = disk only)
EXPECT = {
    "job01": ("Abrir Caja y registrar el nombre", "pino37.txt", "Caja/pino37.txt"),
    "job02": ("Fórmula en Calc y nota", "92", "A1=92"),
    "job03left": ("Cuenta en el nombre de archivo", "83", "57+26=83"),
    "job04": ("Mover un archivo según la nota", None, "-"),
    "job05": ("Resta de tres cifras", "74", "128-54=74"),
    "job06": ("Renombrar sin alterar el contenido", None, "-"),
    "job07": ("Dos celdas confirmadas", None, "A1=21,B1=35"),
    "job08right": ("Crear la carpeta con el resultado", None, "65+17=82"),
    "job09": ("Inventario ordenado", "alba.txt luna.txt", "-"),
    "job10right": ("Operación dentro de Caja", "Total 73", "91-18=73"),
}
CHANGED = {
    "job04": {"Norte": {"sol.txt": "Sol\n"}, "luz.txt": "Luz\n"},
    "job06": {"marea52.txt": "Lista\n", "guia.txt": "Manual\n"},
    "job08right": {"82": {}, "guia.txt": "Manual\n"},
}


def protocol(base):
    original = locked(base)
    manifest = base / "transfer.lock.json"
    ensure(fingerprint(manifest) == LOCK, "transfer lock changed")
    info = json.loads(manifest.read_text())
    ensure(
        original["mode"] == info["mode"] == READY["mode"]
        and info["design"] == freeze()
        and info["pairs"] == [plan(i + 1) for i in range(len(PAIRS))]
        and set(EXPECT) == set(CASES),
        "design changed",
    )
    for name, digest in info["files"].items():
        ensure(fingerprint(Path(__file__).with_name(name)) == digest, "source changed")
    return info["order"]


def grade(home, name, reading, actions):
    _, note, view = EXPECT[name]
    _, files, _, original = CASES[name]
    ensure(home.is_dir() and not home.is_symlink(), "bad home")
    expected = [original] if note is None else [note, note + "\n"]
    visible = reading == view
    if name == "job02":
        # The formula must have been entered literally or seen in the formula bar.
        visible = (visible and "TYPE =23*4" in actions) or reading == "A1=92;=23*4"
    return {
        "note": content(home / "Referencia.txt") in [s.encode() for s in expected],
        "tree": matches(home / "work", CHANGED.get(name, files)),
        "screen": visible,
    }


def evidence(folder):
    return {
        name: {
            part: fingerprint(folder / name / part)
            for part in ("events.jsonl", "initial-view.png", "final-view.png")
        }
        for name in sorted(p.parent.name for p in folder.glob("*/events.jsonl"))
    }


def inputs(events, goal):
    ensure(
        [(p["kind"], p["text"]) for _, k, p in events if k == "input"]
        == [("commit", goal)],
        "unexpected instruction",
    )
    asks = [p for _, k, p in events if k == "ask"]
    ensure(
        asks
        and all(
            p["goal"] == goal and p["seq"] == 1 and p["focus"] == "pointer"
            for p in asks
        ),
        "different user request",
    )


def audit(folder, readings=()):
    tags = protocol(folder.parent)
    i = tags.index(folder.name) + 1
    spec = plan(i)
    ensure(json.loads((folder / "design.json").read_text()) == spec, "changed fixtures")
    ensure(json.loads((folder / "backend.json").read_text()) == READY, "wrong engine")
    receipt = inspect(folder)
    ensure(receipt["resets"] == 2, "two resets required")
    observed = evidence(folder)
    keys = PAIRS[i - 1]
    ensure(set(observed) == set(keys), "wrong tasks")
    src = folder.with_suffix(".readings.json")
    if readings:
        ensure(len(readings) == 2, "two readings")
        rec = {"images": observed, "readings": dict(zip(keys, readings, strict=True))}
    else:
        rec = json.loads(src.read_text())
    ensure(
        observed == rec["images"] and set(rec["readings"]) == set(keys),
        "evidence changed",
    )
    results = {}
    for name in keys:
        path = folder / name
        info = audit_case(path)
        events = [
            json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()
        ]
        inputs(events, CASES[name][2])
        issued = {p["id"] for _, k, p in events if k == "executed"}
        revised = {p["id"] for _, k, p in events if k == "revision"}
        outputs = [p for _, k, p in events if k == "result"]
        actions = [p["text"] for p in outputs if p["id"] in issued]
        count = sum(
            p["id"] not in revised and p["reason"] in ("stop", "length")
            for p in outputs
        )
        ensure(
            info["totals"]["after_cancel"] == 0 and count <= spec["budget"],
            "unsafe or over budget",
        )
        reading = rec["readings"][name]
        ensure(
            isinstance(reading, str) and 0 < len(reading) <= 55, "invalid observation"
        )
        ok = grade(path / "home", name, reading, actions)
        results[name] = {
            "all": all(ok.values()),
            **ok,
            "reading": reading,
            "cue": checkpoint(events),
            "actions": actions,
            "decisions": count,
            "frames": info["totals"]["sent"],
            "seconds": info["active_s"],
            "closed": info["closed"],
            "hash": info["hash"],
        }
    dst = folder.with_suffix(".scores.json")
    if readings:
        ensure(not src.exists() and not dst.exists(), "no regrading")
        for target, data in ((src, rec), (dst, results)):
            with target.open("x") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
    else:
        ensure(results == json.loads(dst.read_text()), "score changed")
    return results


def listing(base):
    for tag in protocol(base):
        for key, item in audit(base / tag).items():
            title, _, view = EXPECT[key]
            checks = [
                "Nota correcta" if item["note"] else "Nota incorrecta en disco",
                "archivos correctos" if item["tree"] else "archivos incorrectos",
            ]
            if view != "-":
                if item["screen"]:
                    checks.append("pantalla: " + item["reading"])
                else:
                    checks.append("pantalla o entrada sin confirmar: " + view)
            yield {
                "path": tag + "/" + key,
                "title": title,
                "chapter": "Tres aplicaciones"
                if CASES[key][0] == "counter"
                else "Dos aplicaciones",
                "status": "ok" if item["all"] else "fail",
                "why": "; ".join(checks)
                + f". {item['decisions']} decisiones en {item['seconds']:.1f} s.",
                "cue": item["cue"],
            }


def export(base):
    name = "Jarvis-Transferencia"
    rows = list(listing(base))
    manifest = base / (name + ".manifest.json")
    with manifest.open("x") as stream:
        json.dump(rows, stream, ensure_ascii=False, indent=2)
    page = base / (name + ".html")
    build(manifest, page)
    print(verify_page(page.read_bytes(), 10, records=(base, name)))


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(Path(sys.argv[2]))
    else:
        print(
            json.dumps(
                audit(Path(sys.argv[1]), sys.argv[2:]), ensure_ascii=False, indent=2
            )
        )
