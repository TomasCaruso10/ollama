"""Post-session selection from complete known runs only. Never loaded during control."""

import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_recovery_family_check import audit, manifest
from desktop_recovery_transfer import CASES
from desktop_recovery_transfer_check import audit as original
from desktop_recovery_transfer_check import protocol

GROUPS = {
    "F": "revMix",
    "G": "revBrief",
    "H": "revDirect",
}
LOCKS = {
    "G": "5d034d2e5cfb5ae13968785f950224d98ee4e0af99142a77e3b48c87205e3604",
    "H": "d0dd4a2f655127992f80f6401129679c8977ebb5cf9f9f17a424515e03223ca0",
}
SOURCES = {
    "F": "5e04b6838099d1fbb483df0b8e679cf1da979db839c55d3f45d438473f8259f9",
    "G": "36b3ec6e88db37cc7db9d19c157fe76f3ad54630783969f5c1b08b2053baecff",
    "H": "d26f2e35cdf11797252b32a6e5c697e3fa05cc5862cd2e6ab70e0783b71f9e93",
}


def metrics(events):
    asks = {p["id"]: t for t, k, p in events if k == "ask"}
    init = [(t, p["id"]) for t, k, p in events if k == "orientation"]
    answers = {p["id"]: p for _, k, p in events if k == "result"}
    sent = {p["id"] for _, k, p in events if k == "executed"}
    ensure(asks and len(init) <= 1 and set(asks) == set(answers), "bad requests")
    start = next(iter(asks))
    begin = asks[start]
    at, key = init[0] if init else (None, None)
    if key is not None:
        ensure(
            answers[key]["reason"] == "stop" and key not in sent and at >= begin,
            "reading is not an action",
        )
    else:
        ensure(not sent, "input without orientation")
    initial = [p for i, p in answers.items() if key is None or asks[i] <= asks[key]]
    return {
        "first": answers[start]["sha"],
        "read": key is not None,
        "reading_s": round(at - begin, 4) if init else None,
        "calls": len(asks),
        "limit_read": sum(p["reason"] == "length" for p in initial),
        "limit_total": sum(p["reason"] == "length" for p in answers.values()),
        "acted": any(answers[k]["text"] not in ("WAIT", "DONE") for k in sent),
        "checks": sum(
            k == "reconsider" and p["review"][0] == "verify" for _, k, p in events
        ),
    }


def collect(base, label):
    group = GROUPS[label]
    if label == "F":
        order = protocol(base)
        ensure(
            fingerprint(Path(__file__).with_name("desktop_reflect.py"))
            == SOURCES[label],
            "different F",
        )
    else:
        lock = base / (group + ".lock.json")
        ensure(fingerprint(lock) == LOCKS[label], "wrong selection lock")
        cfg = json.loads(lock.read_text())
        ensure(
            cfg["data"] == "known" and cfg["source"] == SOURCES[label], "wrong client"
        )
        order = cfg["order"]
    ensure(order == [group + str(i) for i in range(1, 6)], "wrong development order")
    cases = {}
    for tag in order:
        root = base / tag
        scores = (original if label == "F" else audit)(root)
        for job, item in scores.items():
            records = [
                json.loads(x)
                for x in (root / job / "events.jsonl").read_text().splitlines()
            ]
            cases[job] = {
                **metrics(records),
                **{
                    k: item[k]
                    for k in ("all", "seconds", "frames", "closed", "decisions", "hash")
                },
            }
    ensure(tuple(cases) == tuple(CASES), "missing known case")
    return cases


def choose(groups):
    ensure(
        tuple(groups) == tuple(GROUPS)
        and all(tuple(g) == tuple(CASES) for g in groups.values()),
        "incomplete comparison",
    )
    wins = {
        label: {k for k, v in group.items() if v["all"]}
        for label, group in groups.items()
    }
    rank = {
        label: (
            len(wins[label]),
            sum(group[k]["closed"] == "done" for k in wins[label]),
        )
        for label, group in groups.items()
    }
    best = max(rank.values())
    tied = [k for k in rank if rank[k] == best]
    same = set.intersection(*(wins[k] for k in tied))
    times = {
        k: statistics.median(groups[k][j]["seconds"] for j in same) if same else None
        for k in tied
    }
    return min(tied, key=times.get) if same else tied[0]


def stats(cases):
    result = {
        field: sum(v[field] for v in cases.values())
        for field in (
            "all",
            "frames",
            "decisions",
            "calls",
            "read",
            "acted",
            "limit_read",
            "limit_total",
            "checks",
        )
    }
    result["done"] = sum(v["closed"] == "done" for v in cases.values())
    result["good_done"] = sum(
        v["all"] and v["closed"] == "done" for v in cases.values()
    )
    reads = [v["reading_s"] for v in cases.values() if v["read"]]
    result["median_read_s"] = statistics.median(reads) if reads else None
    result["median_s"] = statistics.median(v["seconds"] for v in cases.values())
    return result


def selected(base, *, register=False):
    groups = {k: collect(base, k) for k in GROUPS}
    result = {
        "winner": choose(groups),
        "summary": {k: stats(v) for k, v in groups.items()},
        "same_initial": sum(
            len({group[k]["first"] for group in groups.values()}) == 1 for k in CASES
        ),
        "cases": groups,
        "criteria": fingerprint(Path(__file__).with_name("SELECCION_RECUPERACION.md")),
    }
    file = base / "choice.json"
    if register:
        ensure(not any(base.glob("revFresh*")), "new set already started")
        with file.open("x") as f:
            json.dump(result, f, indent=2)
    ensure(json.loads(file.read_text()) == result, "selection changed")
    return result


def validate_fresh(base):
    winner = selected(base)["winner"]
    config = json.loads((base / "revFresh.lock.json").read_text())
    ensure(
        config["data"] == "new"
        and config["source"] == SOURCES[winner]
        and config["name"] == "revClient" + winner,
        "different client selected",
    )
    return manifest(base, "revFresh")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    output = selected(root, register=sys.argv[2:] == ["select"])
    print({k: v for k, v in output.items() if k != "cases"})
