"""Build the five unselected validation episodes and both development failures.

This is an offline packaging stage. No link to the experimental runtime.
"""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_field_choice import decide

SHOW = (
    (
        "Hold",
        "parcel",
        "Mover sin renombrar",
        "El modelo propuso arrastrar entre dos coordenadas. Se encontró muelle.txt dentro de Entrada y orilla.txt sin cambios en la carpeta original.",
        ("execute", 1, "Arrastre de muelle.txt"),
    ),
    (
        "Hold",
        "ticket",
        "Leer el número correcto",
        "La nota presenta tres números. El remito actual era 2956. Es el único texto que quedó guardado.",
        ("executed", 2, "Número escrito"),
    ),
    (
        "Hold",
        "total",
        "Calcular usando otra ventana",
        "La orden no lleva números. Inkling leyó precio 19 y cantidad 6, ingresó 19*6= y dejó visible 114.",
        ("executed", 1, "La cuenta llegó a la calculadora"),
    ),
    (
        "Hold",
        "rows",
        "Ordenar dos valores en Calc",
        "La nota presenta Sur antes que Norte. B2 quedó en 42 y B3 en 83. El último Enter dejó B4 seleccionada, sin texto pendiente.",
        ("executed", 5, "Segunda celda confirmada"),
    ),
    (
        "Hold",
        "sign",
        "Editar una sola palabra",
        "La palabra PENDIENTE se reemplazó por Costa. Se guardó el resto de la línea sin cambios. La nota de referencia quedó intacta.",
        ("executed", 4, "Se envió Ctrl+S"),
    ),
    (
        "A",
        "rows",
        "Los valores están, falta confirmar",
        "B2 y B3 se leen 53 y 26, pero el cursor sigue en edición. Fijate en la cruz y la marca de confirmar junto a la barra de fórmulas. Dijo DONE. La tarea no se calificó como completa.",
        ("execute", 5, "El modelo declara el final"),
    ),
    (
        "D",
        "sign",
        "Escrito no significa guardado",
        "Inkling envió las teclas para escribir Oeste, pero no guardó. Al cerrar, el archivo seguía diciendo «Guia 731 | PENDIENTE | lote 29».",
        ("executed", 3, "Fin del texto ingresado"),
    ),
)


def make(root, stem):
    root = Path(root)
    ensure(
        not any((root / (stem + ext)).exists() for ext in (".manifest.json", ".html")),
        "already exported",
    )
    decide(root, False)
    manifest = []
    for suffix, key, title, why, cue in SHOW:
        session = "xmasField" + suffix
        outcome = json.loads((root / (session + ".field.json")).read_text())["cases"][
            key
        ]
        passed = suffix == "Hold"
        ensure(
            outcome["pass"] == passed and (not passed or outcome["closed"] == "done"),
            "outcome changed",
        )
        manifest.append(
            {
                "path": session + "/" + key,
                "status": "ok" if passed else "fail",
                "why": why,
                "title": title,
                "chapter": "Validación · cinco pedidos"
                if passed
                else "Desarrollo · dos errores",
                "cue": list(cue),
            }
        )
    path = root / (stem + ".manifest.json")
    with path.open("x") as out:
        json.dump(manifest, out, ensure_ascii=False, indent=2)
    build(path, root / (stem + ".html"))


if __name__ == "__main__":
    make(*sys.argv[1:])
