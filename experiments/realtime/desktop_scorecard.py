"""Blind aggregate of a retention run: public answers only; never ship labels.

Usage: desktop_scorecard.py emit TAG BATCH WAITS EFFORT MODE...
       desktop_scorecard.py score TAG BATCH WAITS EFFORT MODE... < scorecard
"""

import json
import statistics
import sys
from collections import Counter

from bench import OUT
from desktop_retention import QUESTION, digest, insist, outcome, samples


def fingerprint(data):
    return digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def dataset(batch, waits, effort, modes):
    raw = (OUT / (batch + ".input.json")).read_bytes()
    data = json.loads(raw)
    seq = samples(data, int(waits), modes, 67352)
    design = {
        "sha": digest(raw),
        "effort": effort,
        "query": digest(QUESTION.encode()),
        "sequence": fingerprint(seq),
    }
    return data, seq, design


def summarize(row, i, mode, frames, design):
    insist(
        row["source"] == design["sha"]
        and row["effort"] == design["effort"]
        and row["goal"] == design["query"],
        "source mismatch",
    )
    # Use the entire per-turn validator. No key or predicted success travels.
    item = outcome(row, i, mode, frames, {frames[0]: ""})
    t = item["last"]
    return [
        i,
        item["attempts"],
        t["finish"],
        item["reply"],
        round(item["seconds"] * 1000),
        round(t["elapsed"] * 1000),
        t["cached"],
        t["tokens"],
        t["prefill_us"],
    ]


def emit(tag, batch, waits, effort, *modes):
    _, seq, design = dataset(batch, waits, effort, modes)
    raw = (OUT / (tag + ".jsonl")).read_bytes()
    rows = [json.loads(r) for r in raw.splitlines()]
    insist(
        len(rows) == len(seq) and len({x["binary"] for x in rows}) == 1, "incomplete"
    )
    pack = {
        "tag": tag,
        "design": design,
        "trial": digest(raw),
        "binary": rows[0]["binary"],
        "metrics": [
            summarize(r, i, m, f, design)
            for i, ((m, f), r) in enumerate(zip(seq, rows, strict=True))
        ],
    }
    print(
        json.dumps({"summary": pack, "check": fingerprint(pack)}, separators=(",", ":"))
    )


def assess(pack, seq, labels):
    results = {}
    for i, (row, (mode, frames)) in enumerate(zip(pack["metrics"], seq, strict=True)):
        idx, attempts, finish, reply, total, elapsed, cached, tokens, prefill = row
        insist(
            idx == i
            and 0 < attempts <= len(frames)
            and finish in ("eos", "length")
            and 0 <= cached <= tokens
            and 0 <= elapsed <= total
            and prefill >= 0,
            "invalid row",
        )
        label = labels[frames[0]]
        reached = attempts == len(frames)
        results.setdefault(mode, []).append(
            {
                "code": label,
                "entered": reached,
                "finish": finish,
                "exact": reached and finish == "eos" and reply == "TYPE " + label,
                "reply": reply,
                "elapsed_ms": elapsed,
                "prefill_us": prefill,
                "cached": cached,
                "tokens": tokens,
                "total_ms": total,
            }
        )
    return results


def score(tag, batch, waits, effort, *modes):
    data, seq, design = dataset(batch, waits, effort, modes)
    receipt = json.load(sys.stdin)
    pack = receipt["summary"]
    insist(
        receipt["check"] == fingerprint(pack)
        and pack["tag"] == tag
        and pack["design"] == design,
        "integrity",
    )
    where = OUT / "xmas" / batch
    key = json.loads((where / "key.json").read_bytes())
    for i, frame in enumerate(data["starts"]):
        insist(
            (where / f"shot{i:02}/home/Referencia.txt").read_text().strip()
            == key["labels"][frame],
            "altered label",
        )
    insist(data["ready"] == key["ready"], "last image")
    results = assess(pack, seq, key["labels"])
    for mode, rows in results.items():
        last = [r for r in rows if r["entered"]]
        print(
            tag,
            mode,
            len(rows),
            "correct",
            sum(r["exact"] for r in rows),
            "at final",
            len(last),
            dict(Counter(r["finish"] for r in last)),
            "cache",
            sum(r["cached"] > 0 for r in last),
            "ms",
            statistics.median(r["elapsed_ms"] for r in last) if last else None,
        )
    output = OUT / "xmas" / (tag + ".score.json")
    out = json.dumps({"receipt": receipt, "grouped": results}, indent=2)
    if output.exists():
        insist(out == output.read_text(), "another receipt exists")
    else:
        with output.open("x") as f:
            f.write(out)


if __name__ == "__main__":
    {"emit": emit, "score": score}[sys.argv[1]](*sys.argv[2:])
