"""Match baseline, flash and replacement frames by content, not task name."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_pulse import audit, cases
from desktop_recall import reference_pixels


def one(path):
    log = [
        json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()
    ]
    frames = {p["idx"]: p["sha"] for _, k, p in log if k == "frame"}
    asks = [p for _, k, p in log if k == "ask"]
    if len(asks) < 3 or asks[2].get("parent") != asks[1]["id"]:
        return None
    result = {p["id"]: p for _, k, p in log if k == "result"}
    first, notice, latest = asks[:3]
    ensure(
        first["past"] == []
        and notice["past"] == latest["past"]
        and first["goal"] == notice["goal"] == latest["goal"],
        "mixed prompts",
    )
    return {
        "frames": [frames[q["idx"]] for q in asks[:3]],
        "reference": [reference_pixels(path, frames[q["idx"]]) for q in asks[:3]],
        "past": notice["past"],
        "answer": result[latest["id"]]["text"],
        "finish": result[latest["id"]]["reason"],
    }


def compare(left, right):
    if left is None or right is None:
        return {"full": False, "reference": False, "same": False}
    return {
        "full": left["past"] == right["past"] and left["frames"] == right["frames"],
        "reference": left["reference"] == right["reference"],
        "same": left["finish"] == right["finish"] == "stop"
        and left["answer"] == right["answer"],
    }


def pairs(first, second):
    paths = [Path(first), Path(second)]
    plans = [json.loads((p / "plan.json").read_text()) for p in paths]
    ensure(
        plans[0]["seed"] == plans[1]["seed"]
        and [p.get("timing", "original") for p in plans] == ["original", "reverse"]
        and plans[0]["policy"] == plans[1]["policy"] == "pulse",
        "unpaired test",
    )
    ensure(
        (paths[0] / "backend.json").read_bytes()
        == (paths[1] / "backend.json").read_bytes(),
        "engine differs",
    )
    entries = [audit(p)["cases"] for p in paths]
    rows = []
    for name, n, _ in cases(plans[0]["seed"]):
        if not n:
            ensure(
                all(e[name]["quiet_control"] for e in entries),
                "movement without signal",
            )
            continue
        observations = [one(path / name) for path in paths]
        sides = {}
        for e, obs in zip(entries, observations, strict=True):
            r = e[name]
            sides[str(r["offered"])] = {
                "evidence": r,
                "action": obs["answer"] if obs else None,
            }
        ensure(set(sides) == {"1", "4"}, "missing complementary duration")
        rows.append(dict(name=name, arms=sides, **compare(*observations)))
    payload = {
        "matched": rows,
        "totals": {
            length: {
                key: sum(bool(r["arms"][length]["evidence"][key]) for r in rows)
                for key in (
                    "wake_visible",
                    "reported",
                    "typed_with_evidence",
                    "saved",
                    "success",
                )
            }
            for length in ("1", "4")
        },
        "pairs": {
            key: sum(r[key] for r in rows) for key in ("full", "reference", "same")
        },
    }
    Path(str(paths[1]) + ".pulsepair.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )
    print(payload["totals"], payload["pairs"])


if __name__ == "__main__":
    pairs(*sys.argv[1:])
