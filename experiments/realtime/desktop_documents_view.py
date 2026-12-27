"""Build the complete document transfer test, not just its successes."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_documents_check import audit
from desktop_evidence import build

# These labels were transcribed after the trials. They are never used at inference.
REVIEW = (
    ("A", "Lunas", "15441", "remito.txt", "done", 5, None),
    ("B", "Cielo", "11810", "tinto.txt", "unfinished", 6, 6),
    ("C", "Ceibo", "15466", "caja.txt", "unfinished", 2, None),
    ("D", "Plaza", "12871", "sobre.txt", "budget", 10, 10),
)


def entries(base):
    pdfs, zips = [], []
    for key, title, code, wanted, closed, cue, confirmation in REVIEW:
        group = "xmasDoc" + key
        result = audit(base / group)
        doc = result["results"]["booklet"]
        archive = result["results"]["bundle"]
        ensure(
            result["screen"] == [title, code]
            and doc["correct"]
            and doc["closed"] == "done",
            "PDF evidence mismatch",
        )
        ensure(
            archive["correct"] == (key != "C")
            and archive["closed"] == closed
            and archive["original"],
            "ZIP evidence mismatch",
        )
        pdfs.append(
            {
                "path": group + "/booklet",
                "title": title + " · " + code,
                "status": "ok",
                "chapter": "PDF · localizar una ficha",
                "why": f"Al terminar se leen {title} y {code} juntos en la página principal, no solo en la miniatura. El PDF quedó intacto.",
                "cue": ["executed", doc["actions"], "Ir al último gesto"],
            }
        )
        if confirmation is not None:
            ensure(closed in ("unfinished", "budget"), "wrong review")
            why = "Se ve la confirmación de éxito y después hay más clics. Solo se extrajo el archivo pedido, con el contenido correcto. El modelo no anunció el cierre."
            label = "Revisar el diálogo de confirmación"
        elif archive["correct"]:
            why = "Solo se extrajo el archivo solicitado, con su contenido exacto. El modelo anunció el cierre."
            label = "Ver la extracción"
        else:
            why = "No se encontró el archivo pedido junto al ZIP. El modelo no declaró haber terminado."
            label = "Revisar el intento"
        zips.append(
            {
                "path": group + "/bundle",
                "title": "Extraer " + wanted,
                "status": "ok" if archive["correct"] else "fail",
                "chapter": "ZIP · extraer solo un archivo",
                "why": why + " Los dos originales se conservaron.",
                "cue": ["ask" if confirmation else "executed", cue, label],
            }
        )
    return pdfs + zips


def export(base, name):
    root = Path(base)
    manifest, target = [root / (name + ext) for ext in (".manifest.json", ".html")]
    ensure(not target.exists() and not manifest.exists(), "existing export")
    rows = entries(root)
    with manifest.open("x") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    build(manifest, target)


if __name__ == "__main__":
    export(*sys.argv[1:])
