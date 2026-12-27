"""Paired interruption control: keep new prompt framing and path identical.

A full-prompt replacement must not be compared only with a split-prefill
replacement. Both serial and overlap submit the same first two old steps.
"""

import json
import sys
from pathlib import Path

from bench import OUT, ask, power, server
from continuation import LIMIT, generate_ids, message_text
from direct import runnerport
from incremental import eval_request, incremental
from interrupt import switch


def control(port, original, replacement, mode):
    def forward(data):
        return eval_request(port, data)

    if mode == "overlap":
        return switch(port, original, replacement)
    old = []
    if mode == "serial":
        a = forward(dict(original, previous=[]))
        assert not a["eos"] and message_text(a["message"]) is None
        b = forward(dict(original, previous=[a["token"]]))
        old = [a, b]
    elif mode != "fresh":
        raise ValueError(mode)
    return {"old": {"steps": old}, "new": generate_ids(forward, replacement, LIMIT)}


def run(binary, tag, dataset, plan, mode):
    data = json.loads((OUT / (dataset + ".input.json")).read_text())
    cases = {c["uid"]: c for c in data["cases"]}
    pairs = [
        (x["before"], x["after"])
        for x in map(json.loads, (OUT / (plan + ".jsonl")).read_text().splitlines())
    ]
    assert len(pairs) == 24

    def form(uid):
        case = cases[uid]
        return incremental([data["pool"][k] for k in case["keys"]], case["question"])

    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        runner = runnerport(tag)
        for i, (a, b) in enumerate(pairs):
            if i % 6 == 0 and "AC Power" not in power():
                raise RuntimeError("AC required")
            result = control(runner, form(a), form(b), mode)
            result.update(before=a, after=b)
            print(json.dumps(result), file=f, flush=True)
    print(tag, mode, len(pairs), power())


def score(*tags):
    runs = [list(map(json.loads, Path(path).read_text().splitlines())) for path in tags]
    assert len(runs[0]) == 24 and all(
        [(x["before"], x["after"]) for x in rows]
        == [(x["before"], x["after"]) for x in runs[0]]
        for rows in runs
    )
    for path, rows in zip(tags, runs, strict=True):
        assert all(r["new"]["reason"] == "stop" for r in rows)
        for row in rows:
            if "events" in row:
                at = {e[1]: e[0] for e in row["events"]}
                assert at["old_sent"] <= at["cancel"] <= at["old_reply"]
                assert (
                    row["old"]["reason"] == "cancelled" and row["old"]["text"] is None
                )
                assert [e[2] for e in row["events"] if e[1] == "new_send"] == list(
                    range(len(row["new"]["steps"]))
                )
        print(
            Path(path).stem,
            "same response by run",
            [
                sum(
                    a["new"]["text"] == b["new"]["text"]
                    for a, b in zip(rows, other, strict=True)
                )
                for other in runs
            ],
            "same initial cache count by run",
            [
                sum(
                    a["new"]["steps"][0]["cached"] == b["new"]["steps"][0]["cached"]
                    for a, b in zip(rows, other, strict=True)
                )
                for other in runs
            ],
        )


if __name__ == "__main__":
    if sys.argv[1] == "score":
        score(*sys.argv[2:])
    else:
        run(*sys.argv[1:])
