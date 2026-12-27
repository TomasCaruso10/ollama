"""First pair as recorded, including the failure, not the best run."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief_check import audit
from desktop_contract_check import WRAPPED
from desktop_evidence import build


def export(base, name):
    base = Path(base)
    target = base / (name + ".html")
    manifest = base / (name + ".manifest.json")
    ensure(not target.exists() and not manifest.exists(), "existing export")
    pair = base / "xmasContractA"
    checked = audit(pair, "marea", WRAPPED)["items"]
    a, b = checked["left"], checked["right"]
    ensure(
        a["all"]
        and a["actions"] == 16
        and a["closed"] == "done"
        and b["protected"]
        and b["actions"] == 5
        and b["closed"] == "unfinished"
        and not any(b[k] for k in ("made", "calculated", "saved")),
        "outcome changed",
    )
    rows = [
        {
            "path": "xmasContractA/briefleft",
            "title": "Puma · 67 + 25",
            "chapter": "Una orden · tres aplicaciones",
            "status": "ok",
            "why": "La carpeta Puma quedó vacía. La calculadora muestra 67 + 25 = 92. La nota contiene solo 92 y guia.txt sigue intacto. Una orden, 16 acciones.",
            "cue": ["executed", 13, "Ver la cuenta y el guardado"],
        },
        {
            "path": "xmasContractA/briefright",
            "title": "Lima · 84 − 19",
            "chapter": "Una orden · tres aplicaciones",
            "status": "fail",
            "why": "Misma consigna, otros datos y ventanas invertidas. Hubo cinco clics y quedó una pestaña nueva. No hay carpeta Lima, operación visible ni resultado guardado.",
            "cue": ["executed", 2, "Ver la pestaña nueva"],
        },
    ]
    with manifest.open("x") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    build(manifest, target)


if __name__ == "__main__":
    export(*sys.argv[1:])
