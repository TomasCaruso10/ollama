"""Compare full vocabulary greedy next token with normal greedy completion."""

import json
import sys

from bench import OUT, ask, call, clock, power, server
from direct import query, request, runnerport

QUESTION = "These four frames are in chronological order. Which direction is the ball moving? Answer only left or right."


def one(port, frames, q):
    prompt = request(frames, q)
    del prompt["Options"]
    t = clock()
    result = call(port, "/v1/vision/next", prompt)
    result["elapsed"] = clock() - t
    return result


def run(binary, tag):
    frames = json.loads((OUT / "frames.json").read_text())
    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, frames[32:36])
        runner = runnerport(tag)
        for j, base in enumerate([0, 15, 7, 20, 27, 40]):
            for reverse in [j % 2 == 0, j % 2 != 0]:
                ids = list(range(base, base + 4))
                if reverse:
                    ids.reverse()
                images = [frames[k] for k in ids]
                row = {"ids": ids}
                for key, fn in (
                    [("one", one), ("normal", query)]
                    if j % 2
                    else [("normal", query), ("one", one)]
                ):
                    row[key] = fn(runner, images, QUESTION)
                print(json.dumps(row), file=f, flush=True)
                print(
                    ids,
                    *[
                        (row[k]["text"], round(row[k]["elapsed"], 3))
                        for k in ("normal", "one")
                    ],
                    row["one"]["cached"],
                    flush=True,
                )
    print(power())


if __name__ == "__main__":
    run(*sys.argv[1:])
