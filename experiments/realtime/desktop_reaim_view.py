"""Offline double redirects. Review labels never reach the operator or the agent."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_redirect_check import SCHEDULE, audit, read


def story(suffix, side, rec):
    name, _, _, expected, original = SCHEDULE[suffix]
    title = "Calculadora a la " + {"left": "izquierda", "right": "derecha"}[side]
    ensure(
        rec["token_cut"]
        and not rec["in_between"]
        and not rec["cancelled_executed"]
        and rec["math"]
        and rec["untouched"]
        and not rec["late_presses"],
        "changed interruption or final operation",
    )
    prefix = rec["prefix"]
    cut = rec["typing_cut"]
    ensure(
        rec["seen"] == ["ok" if cut else "_", expected, expected]
        and rec["triggers"][:2] == ["typing" if cut else "idle", "token"]
        and rec["prefix_verified"] == rec["partial_sent"] == cut
        and rec["count"] == len(prefix)
        and cut == bool(prefix)
        and (not cut or rec["intended"].startswith(prefix))
        and rec["complete"] == (cut and rec["saved"]),
        "unsupported prefix, manual label or result",
    )
    if cut:
        lead = f"Se alcanzó a escribir «{prefix}». El resto de la frase no se envió."
        mark = ["interrupted", 1, "Ver el corte al escribir"]
    else:
        lead = "No llegó a escribir. No hubo un primer freno de teclado que medir."
        mark = ["cancel_ack", 1, "Ir al retiro de la carpeta"]
    ending = (
        f"El número {expected} quedó guardado en la nota."
        if rec["saved"]
        else f"La calculadora mostró {expected}, pero no se guardó el resultado."
    )
    return {
        "path": f"xmasReaim{suffix}/work{side}",
        "title": title,
        "chapter": f"{name.title()} · doble cambio de orden",
        "status": "ok" if rec["complete"] else "partial" if rec["saved"] else "fail",
        "why": f"{lead} Se anuló el pedido de carpeta durante la generación. {ending} {original} quedó intacto.",
        "cue": mark,
    }


def export(base, name):
    base = Path(base)
    target, manifest = (base / (name + s) for s in (".html", ".manifest.json"))
    ensure(not target.exists() and not manifest.exists(), "existing export")
    rows = []
    for k, (_, order, *_) in SCHEDULE.items():
        group = base / ("xmasReaim" + k)
        reviewed = read(group.with_suffix(".redirect.reading.json"))
        proofs = audit(group)
        for side in order:
            rec = reviewed[side]
            ensure(
                all(rec[f] == v for f, v in proofs[side].items()), "changed recording"
            )
            rows.append(story(k, side, rec))
    with manifest.open("x") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    build(manifest, target)


if __name__ == "__main__":
    export(*sys.argv[1:])
