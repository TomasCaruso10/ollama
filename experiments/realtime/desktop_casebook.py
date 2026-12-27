"""All four reserved workspaces of one preregistered mode, not just wins."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief_check import audit
from desktop_contract_check import DEVICE, LOCK, freeze
from desktop_evidence import build
from desktop_recall import content

CHAPTERS = (
    (
        "G",
        "right",
        "Orilla · un 5 de más",
        "fail",
        "Después del clic en 5, la pantalla de origen muestra 5. Inkling escribe 54+29= y obtiene 583. Guarda 583, no 83, y termina. El ejecutor no corrige la cuenta.",
        ("ask", 9, "El 5 ya estaba en pantalla"),
    ),
    (
        "J",
        "left",
        "Lago · tres resultados correctos",
        "ok",
        "Creó Lago, resolvió 58 + 36 y guardó 94. Repitió varios clics y dos veces Ctrl+S. Los archivos y el resultado visible se verificaron después.",
        ("execute", 9, "Ver el cálculo completo"),
    ),
    (
        "G",
        "left",
        "Valle · sin entrada",
        "fail",
        "El primer intento de generación llegó al límite y no produjo una orden completa. La ficha quedó como estaba.",
        ("result", 1, "Propuesta inconclusa"),
    ),
    (
        "J",
        "right",
        "Monte · quedó a medias",
        "partial",
        "La carpeta Monte existe y está vacía. No se completó la cuenta ni se actualizó la ficha. La última propuesta quedó inconclusa.",
        ("executed", 5, "Después de crear la carpeta"),
    ),
)


def export(base, stem):
    base = Path(base)
    ensure(freeze() == LOCK, "design changed")
    charts = {
        k: audit(base / ("xmasContract" + k), series, DEVICE)["items"]
        for k, series in (("G", "prado"), ("J", "pampa"))
    }
    ensure(
        {(k, s) for k, s, *_ in CHAPTERS}
        == {(k, s) for k in charts for s in charts[k]},
        "missing case",
    )
    cases = []
    for key, side, title, grade, why, cue in CHAPTERS:
        score = charts[key][side]
        ensure(
            score["all"] == (grade == "ok") and score["protected"], "incorrect summary"
        )
        name = f"xmasContract{key}/brief{side}"
        folder = base / name
        data = [
            json.loads(line)
            for line in (folder / "events.jsonl").read_text().splitlines()
        ]
        actions = [q["text"] for _, k, q in data if k == "result" and q.get("text")]
        if key == "G" and side == "right":
            ensure(
                score["closed"] == "done"
                and score["made"]
                and actions[7:9] == ["CLICK 537 470", "TYPE 54+29="]
                and content(folder / "home/Referencia.txt") == b"583\n",
                "incident changed",
            )
        elif key == "J" and side == "left":
            ensure(
                actions.count("KEY CTRL+S") == 2 and score["closed"] == "done",
                "control changed",
            )
        elif side == "left":
            ensure(score["length"] and not score["actions"], "missing silence")
        else:
            ensure(
                score["made"] and not score["saved"] and score["length"], "other result"
            )
        cases.append(
            {
                "title": title,
                "chapter": "Reserva · cuatro fichas",
                "path": name,
                "why": why,
                "cue": list(cue),
                "status": grade,
            }
        )
    manifest = base / (stem + ".manifest.json")
    with manifest.open("x") as fh:
        json.dump(cases, fh, ensure_ascii=False, indent=2)
    build(manifest, base / (stem + ".html"))


if __name__ == "__main__":
    export(*sys.argv[1:])
