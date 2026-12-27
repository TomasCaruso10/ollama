"""Report measurement endpoints independently; a visual signal is not a save."""

import collections
import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_subtle import plan
from desktop_subtle_check import audit

PAIRS = (("duna", "A", "B"), ("isla", "D", "C"))


def summary(rows):
    changed = [r for r in rows if r["target_change"]]
    controls = [r for r in rows if not r["target_change"]]
    exposed = [r for r in changed if r["switch"] and r.get("visible")]
    seen = [r for r in exposed if r["detected"]]
    for r in rows:
        ensure(r["intact"] and not r["stale"], "invalid intervention")
        ensure(not r["detected"] or r in exposed, "trigger with no source change")
    values = [r["trigger_ms"] for r in seen]
    return {
        "planned": len(changed),
        "exposed": len(exposed),
        "early": len(seen),
        "geometry": sum(r["details"] for r in seen),
        "typed_from_new": sum(r["typed_new"] for r in exposed),
        "typed_old": sum(r["typed_old"] for r in exposed),
        "saved": sum(r["saved"] for r in changed),
        "old_on_disk": sum(r["old"] for r in changed),
        "saved_despite_no_trigger": sum(
            r["saved"] and not r["detected"] for r in exposed
        ),
        "ended_after": sum(r["closed_after"] for r in exposed),
        "median_trigger_ms": round(statistics.median(values), 1) if values else None,
        "controls": len(controls),
        "controls_exposed": sum(r["switch"] for r in controls),
        "alarms": sum(r["alarm"] for r in controls),
        "cancelled": sum(r["cancelled"] for r in rows),
        "frames": sum(r["frames"] for r in rows),
    }


def report(base):
    home = Path(base)
    by_mode = collections.defaultdict(list)
    paired = []
    for series, c, d in PAIRS:
        sessions = []
        for monitor, letter in zip(("normal", "detail"), (c, d), strict=True):
            folder = home / ("xmasSubtle" + letter)
            expected = plan(series, monitor)
            ensure(
                json.loads((folder / "plan.json").read_text()) == expected,
                "substitution",
            )
            batch = audit(folder)
            sessions.append(batch["cases"])
            by_mode[monitor].extend(batch["cases"].values())
        for key in sessions[0]:
            a, b = [s[key] for s in sessions]
            if not (a["switch"] and b["switch"]):
                continue
            paired.append(
                {
                    "series": series,
                    "episode": key,
                    "first": a["frame"] == b["frame"],
                    "full": a["pair"] == b["pair"],
                    "source": a["pixels"] == b["pixels"],
                    "change": a["target_change"],
                }
            )
    results = {}
    for monitor, entries in by_mode.items():
        results[monitor] = {"all": summary(entries)}
        for phase in ("idle", "first"):
            results[monitor][phase] = summary(
                [x for x in entries if x["phase"] == phase]
            )
    results["pairs"] = {
        "n": len(paired),
        **{k: sum(x[k] for x in paired) for k in ("first", "full", "source", "change")},
    }
    print(json.dumps(results, sort_keys=True))
    (home / "subtle-report.json").write_text(
        json.dumps({"all": results, "pairs": paired}, indent=2)
    )
    return results


if __name__ == "__main__":
    report(sys.argv[1])
