"""Evaluate the physical device prompt without feeding results to the runner.

All screen readings are post-session. No calibration from expected actions
or the live programs. Re-check the independent effort choice on every run.
"""

import hashlib
import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief import binary, spec
from desktop_brief_check import SIDES, audit
from desktop_contract import NAMES, guide
from desktop_effort_check import proof
from desktop_repeats import report as repetitions

WRAPPED = "envelope-journal2-anchor-minimal"
DEVICE = "device-journal2-anchor-minimal"
ORDERS = ("reason-fine-5", "reason-fine-2", "reason-fine-8", "reason-none")


def scenarios(level):
    ensure(level in ORDERS, "invalid reduced level")
    fast = "device-" + level
    return dict(
        zip(
            "ABCDEFGHIJ",
            [
                ("marea", WRAPPED),
                ("marea", DEVICE),
                ("playa", DEVICE),
                ("playa", WRAPPED),
                ("marea", fast),
                ("playa", fast),
                ("prado", DEVICE),
                ("prado", fast),
                ("pampa", fast),
                ("pampa", DEVICE),
            ],
            strict=True,
        )
    )


def freeze():
    design = {
        "session": [
            [key, spec(name), mode, binary(mode)]
            for level in ORDERS
            for key, (name, mode) in scenarios(level).items()
        ],
        "device": [guide(name) for name in NAMES],
        "plan": Path(__file__).with_name("CONTRATO.md").read_text(),
    }
    return hashlib.sha256(
        json.dumps(design, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def add(rows):
    pool = [case for row in rows for case in row["items"].values()]
    return {
        "episodes": len(pool),
        "done": sum(c["closed"] == "done" for c in pool),
        **{
            k: round(sum(c[k] for c in pool), 3)
            for k in (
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
                "overlap",
            )
        },
    }


def matches(seq):
    return [len({item["items"][side]["first"] for item in seq}) == 1 for side in SIDES]


def report(root):
    seal = json.loads((root / "effort-choice.json").read_text())
    ensure(seal == proof(root), "changed effort selection")
    ensure(freeze() == LOCK, "changed design")
    conditions = scenarios(seal["mode"])

    def path(k):
        return root / ("xmasContract" + k)

    audited = {k: audit(path(k), name, mode) for k, (name, mode) in conditions.items()}
    same = {
        subset: matches([audited[k] for k in subset])
        for subset in ["ABE", "CDF", "GH", "IJ"]
    }
    out = {
        "design": LOCK,
        "modes": conditions,
        "same_jpeg": same,
        "runs": audited,
        "scores": {},
        "repeats": {},
    }
    for group in ("AD", "BC", "EF", "GJ", "HI"):
        counts = add([audited[k] for k in group])
        rep = repetitions([path(k) for k in group])
        out["scores"][group] = counts
        out["repeats"][group] = rep
        print(group, counts, rep["counts"])
    print("identical first observations:", same)
    (root / "contract-report.json").write_text(
        json.dumps(out, indent=2, sort_keys=True) + "\n"
    )
    return out


LOCK = "8c3a042d7333707e8c85647f284a79a66201deefba74a4c48fb5a8163866a325"

if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(freeze())
    elif sys.argv[1] == "report":
        report(Path(sys.argv[2]))
    else:
        raise SystemExit("freeze | report ROOT")
