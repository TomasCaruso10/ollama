"""Select a mode only from the six closed field runs. Never imported by a driver."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_field import TASKS
from desktop_field_check import LOCK, audit

ORDER = ("reason-minimal", "journal2-anchor-minimal", "reason")
RUNS = list(
    zip("ABCDEF", ["river"] * 3 + ["hill"] * 3, ORDER + ORDER[::-1], strict=True)
)
PLAN = "5ac7f1b7e574688c9742d70e60bbff873ae1aa150f56d465c5859a16c3762cef"


def selection(runs):
    ensure(list(runs) == [k for k, _, _ in RUNS], "missing or extraneous series")
    counts = {m: {"score": 0, "limit": 0, "queries": 0} for m in ORDER}
    images = {}
    for tag, series, mode in RUNS:
        report, meta = runs[tag]
        ensure(
            meta
            == {
                "event": "ready",
                "backend": "Inkling",
                "binary": "realtime22",
                "mode": mode,
            },
            "unexpected engine",
        )
        ensure(
            report["series"] == series and set(report["cases"]) == set(TASKS),
            "session mismatch",
        )
        for name, r in report["cases"].items():
            ensure(
                type(r["pass"]) is bool
                and type(r["limit"]) is int
                and type(r["queries"]) is int
                and r["queries"] > 0
                and 0 <= r["limit"] <= r["queries"],
                "invalid counts",
            )
            counts[mode]["score"] += int(r["pass"])
            counts[mode]["limit"] += r["limit"]
            counts[mode]["queries"] += r["queries"]
            images.setdefault(series, {}).setdefault(name, []).append(r["first"])

    def key(m):
        v = counts[m]
        return -v["score"], v["limit"], v["queries"], ORDER.index(m)

    return {
        "plan": PLAN,
        "runs": RUNS,
        "data": LOCK,
        "counts": counts,
        "mode": min(ORDER, key=key),
        "distinct_initial": {
            s: {k: len(set(v)) for k, v in tasks.items()} for s, tasks in images.items()
        },
    }


def decide(root, write=True):
    base = Path(root)
    ensure(
        fingerprint(Path(__file__).with_name("CAMPO.md")) == PLAN, "protocol changed"
    )
    if write:
        ensure(not (base / "xmasFieldHold").exists(), "holdout exists")
    runs = {}
    signatures = {}
    for tag, _, _ in RUNS:
        path = base / ("xmasField" + tag)
        result = audit(path)
        runs[tag] = (result, json.loads((path / "backend.json").read_text()))
        files = [
            path / "design.json",
            path / "backend.json",
            path.with_suffix(".field-readings.json"),
            path.with_suffix(".field.json"),
        ] + [path / name / "events.jsonl" for name in TASKS]
        signatures[tag] = {str(f.relative_to(base)): fingerprint(f) for f in files}
    verdict = selection(runs) | {"sha256": signatures}
    p = base / "field-choice.json"
    content = json.dumps(verdict, indent=2, sort_keys=True) + "\n"
    if write:
        with p.open("x") as f:
            f.write(content)
    else:
        ensure(p.read_text() == content, "selection or evidence changed")
        hold = base / "xmasFieldHold"
        if hold.exists():
            ensure(
                json.loads((hold / "backend.json").read_text())
                == {
                    "mode": verdict["mode"],
                    "binary": "realtime22",
                    "event": "ready",
                    "backend": "Inkling",
                },
                "holdout route",
            )
            ensure(audit(hold)["series"] == "grove", "holdout stimulus")
    print(verdict["mode"], verdict["counts"], verdict["distinct_initial"])


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("seal", "verify"):
        sys.exit("seal|verify DIR")
    decide(sys.argv[2], sys.argv[1] == "seal")
