"""Offline verification of the externally disturbed examples."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_recovery_check import audit, expected
from desktop_recovery_view import row
from desktop_showcase import verify_page
from desktop_slip import MODE, Counter


def verify_stimulus(path, value):
    extra = json.loads((path / "stimulus.json").read_text())
    counter = Counter()
    turns = {}
    marker = None
    asks = 0
    effect = None
    events = [
        json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()
    ]
    for t, k, p in events:
        if k == "result":
            turns[p["id"]] = p
        if counter.advance(k, p):
            ensure(
                extra["after"] == p["id"]
                and extra["event_time"] == t
                and extra["key"] == "0"
                and turns[p["id"]]["text"] == "TYPE " + value,
                "wrong stimulus",
            )
            marker = p["id"]
        if k == "ask":
            asks += 1
            if marker and not effect:
                ensure(
                    p["receipt"] == marker and p["past"][-1] == "TYPE " + value,
                    "stimulus leaked",
                )
                effect = (asks, p["id"])
    ensure(effect and turns[effect[1]]["reason"] == "stop", "missing reaction")
    return effect[0], turns[effect[1]]["sha"]


def export(base, name):
    base = Path(base)
    listing = []
    for tag, series in (("revSlipA", "pampa"), ("revSlipB", "prado")):
        root = base / tag
        data = audit(root)
        ensure(
            data["mode"] == MODE
            and data["series"] == series
            and json.loads((root / "external.json").read_text())
            == {"key": "0", "after_type": 3},
            "protocol mismatch",
        )
        for side in ("left", "right"):
            folder, value = expected(series, side)
            item = row(base, tag, side, "Interferencia externa", data)
            point, digest = verify_stimulus(base / item["path"], value)
            print(folder, digest)
            saved = (base / item["path"] / "home/Referencia.txt").read_text().strip()
            ensure(saved in (value, value + "0"), "different observation")
            item["why"] = (
                f"El banco agregó un 0 tras la tercera escritura. Inkling vio {value}0. En disco quedó {saved}. "
                + item["why"]
            )
            item["cue"] = ["ask", point, "Ver el cero extra · primera consulta"]
            listing.append(item)
    manifest = base / (name + ".manifest.json")
    page = base / (name + ".html")
    with manifest.open("x") as f:
        json.dump(listing, f, ensure_ascii=False, indent=2)
    build(manifest, page)
    print(verify_page(page.read_bytes(), 4, records=(base, name)))


if __name__ == "__main__":
    export(*sys.argv[1:])
