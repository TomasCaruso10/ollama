"""Offline replay of events in the paired geometry test. No image overlays."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_subtle_pairs import report

EPISODES = (
    (
        "B",
        "view05",
        "6521 → 6527 · se reactiva",
        "Al principio las notas coinciden y el modelo responde DONE. El cambio es una sola cifra en la nota de la izquierda. El monitor dispara otra consulta. El modelo elige reemplazar el texto; el archivo terminó en 6527.",
        ("wake", 1, "Reactivación sin otra orden"),
        True,
    ),
    (
        "A",
        "view05",
        "6521 → 6527 · no se reactiva",
        "Mismo encargo, misma cifra nueva. El monitor original no reaccionó. El ensayo terminó tras seis segundos de espera. El archivo siguió diciendo 6521.",
        ("idle", 1, "Pausa justo antes del cambio"),
        False,
    ),
    (
        "C",
        "view00",
        "3891 → 3821 · descartar y revisar",
        "La orden ya estaba en curso. La revisión retiró la propuesta al cambiar los píxeles. La segunda observación produjo 3821 y el documento quedó guardado.",
        ("revision", 1, "Cambio durante generación"),
        True,
    ),
    (
        "D",
        "view00",
        "3891 → 3821 · sin detección inmediata",
        "El primer gesto fue un clic y no escribir. En su próxima consulta el modelo volvió a mirar, y también acertó 3821. Un archivo correcto no prueba que se haya interrumpido nada.",
        ("execute", 1, "Primera acción sin revisión"),
        True,
    ),
    (
        "B",
        "view01",
        "2395 → 2396 · no lo detecta",
        "Con el monitor nuevo aún hay cambios imperceptibles para la regla. Se escribió 2396 después de un clic y otra observación. Es un acierto final pero una detección fallida.",
        ("execute", 1, "El siguiente paso da otra oportunidad"),
        True,
    ),
    (
        "C",
        "view07",
        "5361 → 5361 · sin cambio",
        "La fuente se intercambia por otra con la misma cifra. Al no haber una diferencia suficiente en la imagen no se reanuda la tarea. El archivo no cambió.",
        ("idle", 1, "Control sin alarma"),
        True,
    ),
)


def manifest(base):
    base = Path(base)
    totals = report(base)
    ensure(totals["pairs"]["source"] == 16, "different left pixels")
    rows = []
    for index, (letter, case, title, why, cue, success) in enumerate(EPISODES):
        tag = "xmasSubtle" + letter
        counts = json.loads((base / (tag + ".subtle.json")).read_text())["cases"][case]
        ensure(
            counts["saved"] == success
            and counts["detected"] == (cue[0] in ("revision", "wake"))
            and not counts["alarm"],
            "unexpected result",
        )
        rows.append(
            {
                "path": tag + "/" + case,
                "status": "ok" if success else "fail",
                "title": title,
                "why": why,
                "chapter": ("Tras un DONE", "Durante la respuesta", "Controles")[
                    index // 2
                ],
                "cue": list(cue),
            }
        )
    return rows


def export(base, stem):
    listing = manifest(base)
    file = Path(base) / (stem + ".manifest.json")
    with file.open("x") as out:
        json.dump(listing, out, indent=2, ensure_ascii=False)
    build(file, Path(base) / (stem + ".html"))


if __name__ == "__main__":
    export(*sys.argv[1:])
