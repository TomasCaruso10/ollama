"""Audit a fixed-frame counterfactual after both engines have exited."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_cross import design, validate
from desktop_reuse import fingerprint, request, sha

LOCK = "a4bd4bfd3724b33eee876d1e14725da7fd21aee1a367daf5b177cdfe22a7b0d3"


def replay(records, spec, engine, order, seal):
    validate(spec)
    ensure(fingerprint(spec) == seal, "bad inputs")
    layout = {"P": [0, 3, 1, 2], "Q": [2, 1, 3, 0]}
    ensure([x["case"] for x in records] == layout[order], "missing or reordered trial")
    idx = 0
    replies = {}
    for row in records:
        n = row["case"]
        ensure(
            (row["seal"], row["binary"], row["order"]) == (seal, engine, order),
            "wrong build",
        )
        path = row["turns"]
        ensure(
            [src["view"] for src in path] == spec[n]["views"],
            "missing or wrong observation",
        )
        answers = []
        for turn in path:
            idx += 1
            q = request(idx, spec[n]["goal"], answers[-1] if answers else None)
            q["past"] = answers.copy()
            ensure(turn["prompt"] == fingerprint(q), "unexpected prompt")
            ensure(
                turn["history"] == [[n, n] for n in range(idx - len(answers), idx)],
                "wrong context",
            )
            ensure(
                turn["metrics"]["reason"] == "stop" and isinstance(turn["reply"], str),
                "no terminal result",
            )
            answers.append(turn["reply"])
        replies[n] = answers
    return replies


def load(path, engine, order):
    spec = design(path.parent)
    raw = (path / "answers.jsonl").read_bytes()
    ensure(sha(raw) == (path / "finished.sha256").read_text(), "not closed or changed")
    return replay(
        [json.loads(line) for line in raw.splitlines()], spec, engine, order, LOCK
    )


def compare(left, right, order):
    a = load(Path(left), "realtime24", order)
    b = load(Path(right), "realtime25", order)
    print("order", order)
    for i in range(4):
        print(i, "equal histories before final", a[i][:-1] == b[i][:-1], a[i], b[i])
    for x in (a, b):
        print(
            "changed second frame, same preceding outputs",
            [x[i][:-1] == x[i + 1][:-1] for i in (0, 2)],
        )
    print(
        "identical per step",
        sum(x == y for i in a for x, y in zip(a[i], b[i], strict=True)),
        "of",
        sum(map(len, a.values())),
    )


if __name__ == "__main__":
    compare(*sys.argv[1:])
