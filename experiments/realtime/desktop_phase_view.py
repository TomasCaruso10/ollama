"""Bundle both temporal conditions, before/after, for every motion task."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_motion import plan
from desktop_motion_check import audit


def entries(base, deck):
    tags = {"mar": ("B", "F"), "sol": ("C", "E")}[deck]
    checks = json.loads((base / "phase-report-BCEF.json").read_text())["sessions"]
    export = []
    audited = {}
    for k, mode in zip(tags, ("both", "stripe"), strict=True):
        folder = base / ("xmasMotion" + k)
        scenario, rows = audit(folder)
        ensure(scenario == plan(deck, mode), "different plan")
        audited[k] = rows
    for name, example in sorted(plan(deck, "both")["cases"].items()):
        prev, after = example["before"], example["after"]
        change = prev != after
        for k, label in zip(tags, ("Fase exacta", "Fase con tolerancia"), strict=True):
            f = "xmasMotion" + k + "/" + name
            row = audited[k][name]
            case = checks[k][name]
            ensure(
                case["live_revisions"] == row["revoked"]
                and row["intact"]
                and row["stale"] == 0
                and case["correct"] == row["saved"]
                and row["different"] == change,
                "changed results",
            )
            events = [
                json.loads(l)
                for l in (base / f / "events.jsonl").read_text().splitlines()
            ]
            acts = [q["op"] for t, e, q in events if e == "execute"]
            ensure(len(acts) == case["aligned_including_done"], "dispatch count")
            if "TYPE" in acts:
                cue = acts.index("TYPE") + 1
                mark = "Ir al primer intento de escribir"
            else:
                cue = 1
                mark = "Ver primer gesto"
            outcome = (
                "Quedó el código correcto."
                if row["saved"]
                else "No se guardó el código correcto."
            )
            detection = (
                ("Revisión inmediata." if row["fine"] else "Sin revisión inmediata.")
                if change
                else "Control con la misma cifra."
            )
            export.append(
                {
                    "path": f,
                    "title": label,
                    "chapter": (
                        prev + " → " + after if change else prev + " · sin cambio"
                    ),
                    "status": "ok" if row["saved"] else "fail",
                    "why": f"{outcome} {detection} {row['revoked']} revisiones de pantalla en {case['seconds']:.1f} s. Las revisiones no son gestos ni respuestas completas del modelo.",
                    "cue": ["execute", cue, mark],
                }
            )
    return export


def run(root):
    base = Path(root)
    for deck in ("mar", "sol"):
        stem = base / ("Jarvis-fases-" + deck)
        dest = stem.with_suffix(".html")
        manifest = stem.with_suffix(".manifest.json")
        ensure(not dest.exists() and not manifest.exists(), "export exists")
        rows = entries(base, deck)
        with manifest.open("x") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        build(manifest, dest)


if __name__ == "__main__":
    run(*sys.argv[1:])
