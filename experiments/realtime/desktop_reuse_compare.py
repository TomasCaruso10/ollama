"""After both runs, compare unmodified proposals, timing, cache and tokens."""

import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_costs import summarize
from desktop_reuse import MODES, PHASES, cases, fingerprint, order, request, sha

SAMPLE = "638723dbd96024c8603de84c9a8dbc0c36c66d54c832e6e100ecbdabca23259b"


def read(root, records, tag, slot):
    path = Path(root) / tag
    raw = (path / "reuse.jsonl").read_bytes()
    ensure(sha(raw) == (path / "finished.sha256").read_text(), "tampered log")
    rows = [json.loads(line) for line in raw.splitlines()]
    phase, m = PHASES[slot]
    ensure(
        fingerprint(records) == SAMPLE and [r["case"] for r in rows] == order(phase),
        "wrong sample",
    )
    j = 0
    for row in rows:
        ensure(
            row["mode"] == MODES[m]
            and row["phase"] == phase
            and row["binary"] == "realtime22"
            and row["hash"] == SAMPLE,
            "configuration",
        )
        seq = row["turns"]
        expect = records[row["case"]]
        ensure(len(seq) == (2 if seq[0]["reason"] == "stop" else 1), "incomplete pair")
        for pos, item in enumerate(seq):
            j += 1
            ensure(
                item["view"] == expect["views"][pos] and item["id"] == j,
                "wrong observation",
            )
            ensure(
                fingerprint(
                    request(j, expect["goal"], seq[0]["reply"] if pos else None)
                )
                == item["prompt"],
                "revised prompt",
            )
            ensure(
                item["reason"] in ("stop", "length")
                and 0 <= item["cached"] <= item["tokens"]
                and item["cuts"] == ([seq[0]["tokens"], 0] if pos and m else None),
                "boundaries",
            )
    return {r["case"]: r["turns"] for r in rows}


def equal(a, b):
    return (a["reason"], a["reply"]) == (b["reason"], b["reply"])


def pair(a, b):
    if not equal(a[0], b[0]) or len(a) < 2 or len(b) < 2:
        return "different_first_or_missing"
    ensure(a[1]["view"] == b[1]["view"], "image mismatch")
    # Prompt includes job, frame and receipt numbers. Don't pair different tickets.
    if a[1]["prompt"] != b[1]["prompt"] or a[0]["prompt"] != b[0]["prompt"]:
        return "different_ids"
    ensure(a[1]["tokens"] == b[1]["tokens"], "context length")
    return "equal" if equal(a[1], b[1]) else "different_final"


def report(root, *tags):
    ensure(
        len(tags) == len(PHASES) and len(set(tags)) == len(PHASES), "incomplete ABBA"
    )
    data = cases(root)
    plain, cut, cut2, plain2 = [read(root, data, tag, i) for i, tag in enumerate(tags)]
    entries = []
    for phase, (first, second) in zip(
        ("P", "Q"), ((plain, cut), (plain2, cut2)), strict=True
    ):
        for i in order(phase):
            a, b = first[i], second[i]
            entries.append(
                {"phase": phase, "i": i, "status": pair(a, b), "baseline": a, "cut": b}
            )
    summary = {"n": len(entries)}
    for label in (
        "different_first_or_missing",
        "different_ids",
        "equal",
        "different_final",
    ):
        summary[label] = sum(r["status"] == label for r in entries)
    for typed in ("matched_input", "matched_output"):
        keep = [
            r
            for r in entries
            if r["status"] == "equal"
            or (typed == "matched_input" and r["status"] == "different_final")
        ]
        if not keep:
            continue
        summary[typed] = {
            k: summarize([r[k][1] for r in keep]) for k in ("baseline", "cut")
        }
        summary[typed]["paired_savings_ms"] = {
            k: round(
                statistics.median(
                    (r["baseline"][1][k] - r["cut"][1][k]) / 1000 for r in keep
                ),
                3,
            )
            for k in ("elapsed_us", "prefill_us", "eval_us")
        }
    path = Path(root) / "boundary-compare.json"
    path.write_text(
        json.dumps({"summary": summary, "tags": tags, "entries": entries}, indent=2)
        + "\n"
    )
    print(json.dumps({k: v for k, v in summary.items() if isinstance(v, int)}))
    for k in ("matched_input", "matched_output"):
        if k in summary:
            print(
                k,
                summary[k]["paired_savings_ms"],
                [(m, summary[k][m]["cache_hit"]) for m in ("baseline", "cut")],
            )


if __name__ == "__main__":
    report(*sys.argv[1:])
