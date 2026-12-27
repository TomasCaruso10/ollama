"""Replay all six scheduled timings per series without equating stop with undo."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_drag_check import audit
from desktop_evidence import build


def label(r):
    status = r["status"]
    state = r["files"]
    location = {
        "moved": "El archivo llegó a Entrada.",
        "original": "Los dos archivos quedaron en origen.",
        "different": "El estado final no coincide con ninguno de los dos previstos.",
    }[state]
    if status == "not_driven":
        return "partial", "No hubo un arrastre que interrumpir. " + location
    if status == "partial":
        segment = f"Se retiró el permiso tras {r['sent'] - 2} de los 20 movimientos del trayecto."
    elif status == "before_button":
        segment = "El retiro llegó antes de apretar el botón."
    elif status == "full_path":
        segment = "Ya habían salido los 20 movimientos, aunque aún no se había notificado el final del gesto."
    elif status == "finished":
        segment = "Se ejecutó el arrastre completo."
    else:
        raise ValueError("unexpected gesture phase")
    note = (
        f"Retiro local a los {r['elapsed_ms']:.1f} ms desde el inicio registrado del gesto. "
        f"{segment} {location} Al final no quedó ningún botón apretado."
    )
    # The badge describes the file transfer, not a safety guarantee.
    return (
        "ok" if state == "moved" else "partial" if state == "original" else "fail"
    ), note


def export(base, name):
    base = Path(base)
    target = base / (name + ".html")
    manifest = base / (name + ".manifest.json")
    ensure(not target.exists() and not manifest.exists(), "existing export")
    rows = []
    for key in ("A", "B", "C"):
        tag = "xmasBrake" + key
        for r in sorted(audit(base / tag), key=lambda a: a["delay"]):
            status, why = label(r)
            path = tag + "/release" + str(r["delay"])
            item = {
                "path": path,
                "title": f"Mover el archivo · {r['delay']} ms",
                "chapter": f"Grupo {key} · frenar no deshace",
                "why": why,
                "status": status,
            }
            if r["status"] != "not_driven":
                actions = [
                    p["id"]
                    for t, k, p in map(
                        json.loads,
                        (base / path / "events.jsonl").read_text().splitlines(),
                    )
                    if k == "execute"
                ]
                item["cue"] = [
                    "execute",
                    1 + actions.index(r["ticket"]),
                    "Ir al comienzo del arrastre",
                ]
            rows.append(item)
    with manifest.open("x") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    build(manifest, target)


if __name__ == "__main__":
    export(*sys.argv[1:])
