"""Same task, same visible digits, only one persisted. No interpretation online."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief_check import audit
from desktop_contract_check import DEVICE
from desktop_evidence import build
from desktop_recall import content


def pairing(base):
    recorded = []
    for saved in (True, False):
        tag = "xmasContractJ" if saved else "xmasRoomJ"
        mode = DEVICE if saved else DEVICE + "-room384"
        event = audit(base / tag, "pampa", mode)["items"]["left"]
        ensure(
            event["calculated"]
            and event["made"]
            and event["protected"]
            and event["closed"] == "done"
            and event["saved"] == event["all"] == saved,
            "different outcome",
        )
        src = base / tag / "briefleft"
        rows = list(map(json.loads, (src / "events.jsonl").read_text().splitlines()))
        moves = [(p["op"], p["args"]) for t, k, p in rows if k == "execute"]
        tail = [("TYPE", ["94"])]
        if saved:
            tail += [("KEY", ["Control_L", "s"])] * 2
        tail.append(("DONE", []))
        ensure(len(moves) == 20 and moves[-len(tail) :] == tail, "different inputs")
        file = content(src / "home/Referencia.txt")
        ensure(
            file == (b"94\n" if saved else b"Carpeta: Lago\nCuenta: 58 + 36\n"),
            "different disk contents",
        )
        recorded.append(
            (
                next(p["sha"] for _, k, p in rows if k == "frame"),
                {
                    "path": tag + "/briefleft",
                    "title": "Lago · " + ("512 tokens" if saved else "896 tokens"),
                    "status": "ok" if saved else "fail",
                    "chapter": "Mismo 94 · dos archivos distintos",
                    "why": (
                        "Después de escribir 94, Inkling pulsó Ctrl+S dos veces y dijo DONE. En disco solo quedaron 94 y un salto de línea."
                        if saved
                        else "Después de escribir 94 dijo DONE. No guardó. El archivo seguía diciendo «Carpeta: Lago» y «Cuenta: 58 + 36»."
                    ),
                    "cue": [
                        "execute",
                        len(moves) - len(tail) + 1,
                        "Saltar a la escritura de 94",
                    ],
                },
            )
        )
    ensure(recorded[0][0] == recorded[1][0], "different initial image")
    return [r[1] for r in recorded]


def export(base, name):
    base = Path(base)
    target = base / (name + ".html")
    manifest = base / (name + ".manifest.json")
    ensure(not target.exists() and not manifest.exists(), "existing export")
    items = pairing(base)
    with manifest.open("x") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    build(manifest, target)


if __name__ == "__main__":
    export(*sys.argv[1:])
