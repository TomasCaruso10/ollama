"""Offline only: sealed five-family comparison plus correction while generating.
The input harness never imports this module. See ESFUERZO.md.
"""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_effort_run import CASES, CHECK, DEVELOPMENT, REFERENCE, design, freeze
from desktop_epochs import inspect
from desktop_metrics import audit_case
from desktop_recall import content

LOCK = {
    "base": "1c8b642e569d65a0283acb8d9bc0bc4b559e6c2eb6334754e80f309bdaa80697",
    "bosque": "00bb8d82fa3fa83f7b7d2daf65831705f30661975e1a24b10f0927e4d1f30a13",
    "sierra": "985bcdf884dc3165a5bf4cd9dd52aa25068513ff71014eb49ae67770ec1db800",
}
PLAN = "6f8b3459eda19681a6afe9adc597861af15aa4688995f5210719eb613f0cba91"
KEY = {
    "base": (
        "Navidad 27",
        "121",
        "Nieve",
        {"lago.txt": "6", "sol.txt": "5"},
        "mora.txt",
        "A1",
        "102",
        "Enero",
    ),
    "bosque": (
        "Lago 83",
        "52",
        "Sendero",
        {"brisa.txt": "Madera", "puma.txt": "Azufre"},
        "algas.txt",
        "B2",
        "73",
        "Costa 12",
    ),
    "sierra": (
        "Pase 57",
        "92",
        "Cedro",
        {"cable.txt": "Tengo", "nube.txt": "Mango"},
        "metal.txt",
        "C2",
        "60",
        "Tarde 47",
    ),
}


def files_are(work, names):
    return (
        work.is_dir()
        and not work.is_symlink()
        and not work.parent.is_symlink()
        and {p.name for p in work.iterdir()} == set(names)
    )


def state(work, series, case, readings):
    text, calc, new, renamed, source, cell, value, revised = KEY[series]
    if case in ("note", "revise"):
        target = (text if case == "note" else revised).encode()
        return files_are(work, ["note.txt"]) and content(work / "note.txt") in (
            target,
            target + b"\n",
        )
    if case == "rename":
        return (
            readings["side"] == source
            and files_are(work, renamed)
            and all(
                content(work / name) == (val + "\n").encode()
                for name, val in renamed.items()
            )
        )
    if case == "folder":
        extras = design(series)["cases"][case][1]
        return (
            files_are(work, [new, *extras])
            and files_are(work / new, [])
            and all(
                content(work / name) == val.encode() for name, val in extras.items()
            )
        )
    if case == "sum":
        return readings["calculator"] == calc
    ensure(case == "formula", "unknown episode")
    return (
        readings["cell"] == cell
        and readings["confirmed"]
        and readings["value"] == value
    )


def signs(root):
    return {
        name: {
            p: fingerprint(root / ("eff" + name) / p)
            for p in ("events.jsonl", "initial.png", "final.png")
        }
        for name in CASES
    }


def observe(folder, calculator, cell, value, confirm, side):
    """Use _ for missing/unconfirmed. Side = filename at instructed side BEFORE."""
    root = Path(folder)
    ensure(
        confirm in ("yes", "no")
        and all(0 < len(i) < 80 for i in (calculator, cell, value, side)),
        "reading",
    )
    data = {
        "signs": signs(root),
        "calculator": calculator,
        "cell": cell,
        "value": value,
        "confirmed": confirm == "yes",
        "side": side,
    }
    with Path(str(root) + ".eff.readings.json").open("x") as fd:
        json.dump(data, fd, indent=2, sort_keys=True)


def inputs_ok(rows, task):
    prompts = list(task[2:])
    ensure(
        [(p["kind"], p["text"]) for _, k, p in rows if k == "input"]
        == [("commit", prompt) for prompt in prompts],
        "input mismatch",
    )
    asks = [p for _, k, p in rows if k == "ask"]
    ensure(
        asks
        and {p["seq"] for p in asks} == set(range(1, len(prompts) + 1))
        and all(p["goal"] == prompts[p["seq"] - 1] for p in asks),
        "stale prompt",
    )
    if len(prompts) > 1:
        old = {p["id"] for p in asks if p["seq"] == 1}
        ensure(
            not any(k == "execute" and p["id"] in old for _, k, p in rows),
            "executed before replacement",
        )
        rev = [
            (i, p["id"])
            for i, (_, k, p) in enumerate(rows)
            if k == "revision" and p["reason"] == "text"
        ]
        ensure(
            len(rev) == 1
            and rev[0][1] in old
            and any(
                k == "first" and p["id"] == rev[0][1] for _, k, p in rows[: rev[0][0]]
            ),
            "no genuine replacement after first signal",
        )


def audit(folder, series=None, mode=None):
    root = Path(folder)
    spec = json.loads((root / "design.json").read_text())
    series = series or spec["series"]
    ensure(
        freeze(series) == LOCK[series] and spec == design(series),
        "stimuli have changed",
    )
    meta = json.loads((root / "backend.json").read_text())
    mode = mode or meta["mode"]
    ensure(
        meta
        == {
            "event": "ready",
            "mode": mode,
            "binary": "realtime23",
            "backend": "Inkling",
        }
        and mode in DEVELOPMENT.values(),
        "engine",
    )
    receipts = inspect(root)
    ensure(receipts["resets"] == len(CASES), "extra episode")
    results = {}
    readings = json.loads(Path(str(root) + ".eff.readings.json").read_text())
    ensure(signs(root) == readings["signs"], "readings changed")
    for name in CASES:
        p = root / ("eff" + name)
        summary = audit_case(p)
        rows = [json.loads(x) for x in (p / "events.jsonl").read_text().splitlines()]
        inputs_ok(rows, spec["cases"][name])
        actual = state(p / "home" / "work", series, name, readings)
        stats = summary["totals"]
        ensure(stats["after_cancel"] == 0, "action escaped")
        results[name] = {
            "pass": actual,
            "wall": summary["active_s"],
            "done": stats["done"],
            "sent": stats["sent"],
            "during": stats["during"],
            "queries": stats["queries"],
            "cancelled": stats["cancelled"],
            "physical": stats["physical"],
            "first": summary["signals"].get("first_press", []),
            "length": sum(
                k == "result" and p.get("reason") == "length" for _, k, p in rows
            ),
            "hash": summary["hash"],
        }
    summary = {
        "series": series,
        "mode": mode,
        "receipts": receipts,
        "results": results,
        "score": sum(m["pass"] for m in results.values()),
        "elapsed": round(sum(m["wall"] for m in results.values()), 4),
        "penalized": round(
            sum(max(m["wall"], 0 if m["pass"] else 180) for m in results.values()), 4
        ),
    }
    print(
        root.name,
        mode,
        summary["score"],
        summary["elapsed"],
        [(n, int(r["pass"]), r["done"]) for n, r in results.items()],
    )
    Path(str(root) + ".eff.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    return summary


def select(dev):
    ensure(
        list(dev) == list(DEVELOPMENT)
        and all(
            r["mode"] == DEVELOPMENT[name] and r["series"] == "base"
            for name, r in dev.items()
        ),
        "development sequence",
    )
    return min(
        (r for r in dev.values() if r["mode"] != REFERENCE),
        key=lambda r: (-r["score"], r["penalized"]),
    )["mode"]


def proof(base):
    ensure(fingerprint(Path(__file__).with_name("ESFUERZO.md")) == PLAN, "plan changed")
    root = Path(base)
    reports = {
        key: audit(root / ("xmasEffort" + key), "base", mode)
        for key, mode in DEVELOPMENT.items()
    }
    return {
        "mode": select(reports),
        "frozen": LOCK,
        "plan": PLAN,
        "dev": {
            k: fingerprint(root / ("xmasEffort" + k + ".eff.json")) for k in DEVELOPMENT
        },
    }


def seal(base):
    choice = proof(base)
    with (Path(base) / "effort-choice.json").open("x") as fd:
        json.dump(choice, fd, indent=2)
    print("candidate", choice["mode"])


def verify(base):
    root = Path(base)
    choice = json.loads((root / "effort-choice.json").read_text())
    ensure(choice == proof(root), "selection changed")
    results = {
        tag: audit(
            root / ("xmasEffort" + tag),
            series,
            choice["mode"] if candidate else REFERENCE,
        )
        for tag, series, candidate in CHECK
    }
    (root / "effort-reserved.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    {"observe": observe, "audit": audit, "seal": seal, "verify": verify}[sys.argv[1]](
        *sys.argv[2:]
    )
