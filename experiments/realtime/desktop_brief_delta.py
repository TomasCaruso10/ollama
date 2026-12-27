"""Offline contrast only; one run per condition and layout."""

import json
import sys
from pathlib import Path

from desktop_brief import ALLOCATED, MODES, RUNS
from desktop_brief_check import SIDES, audit


def compare(root):
    rows = []
    for (s, (name, mode)), v in zip(RUNS.items(), "EFGH", strict=True):
        a, b = (
            audit(root / ("xmasBrief" + s), name, mode),
            audit(root / ("xmasBrief" + v), name, ALLOCATED[MODES.index(mode)]),
        )
        for side in SIDES:
            ref = a["items"][side]
            cap = b["items"][side]
            rows.append(
                {
                    "series": name,
                    "mode": mode,
                    "side": side,
                    "same": ref["first"] == cap["first"],
                    "ref": ref,
                    "cap": cap,
                }
            )
    print("identical initial JPEGs", sum(x["same"] for x in rows))
    summary = {}
    for k in ("ref", "cap"):
        summary[k] = {
            m: round(sum(x[k][m] for x in rows), 3)
            for m in (
                "all",
                "calculated",
                "made",
                "saved",
                "protected",
                "clean",
                "length",
                "actions",
                "total",
                "received",
                "queries",
            )
        }
        print(k, summary[k])
    (root / "brief-delta.json").write_text(
        json.dumps({"rows": rows, "totals": summary}, indent=2)
    )


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
