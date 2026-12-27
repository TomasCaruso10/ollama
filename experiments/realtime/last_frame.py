"""Counterfactuals: the last frame alone determines where the ball moved."""

import base64
import json
import random
import sys

from bench import OUT
from incremental import incremental
from next_token import QUESTION


def make(mixed=False):
    from camera import frame

    rows = []
    for j, base in enumerate(
        [12 * i + 5 + i % 2 for i in range(7, 19)] if mixed else [5, 18, 30, 41, 54, 65]
    ):
        prefix = [base] * 3
        for width in (96, 160) if mixed else (160, 96, 64):
            for delta in (2, 4) if mixed else (4,):
                for side in (1, -1) if j % 2 == 0 else (-1, 1):
                    images = [frame(k, 4, 160) for k in prefix] + [
                        frame(base + side * delta, 4, width)
                    ]
                    rows.append(
                        {
                            "ids": [*prefix, base + side * delta],
                            "width": width,
                            "images": [base64.b64encode(im).decode() for im in images],
                        }
                    )
    if mixed:
        random.Random(122323).shuffle(rows)
    (OUT / ("mixed.json" if mixed else "branches.json")).write_text(json.dumps(rows))


def run(binary, tag, dataset="branches"):
    import statistics

    from bench import ask, power, server
    from incremental import eval_request, runnerport

    data = json.loads((OUT / (dataset + ".json")).read_text())
    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        runner = runnerport(tag)
        times = {}
        for row in data:
            images = row.pop("images")
            a = eval_request(runner, incremental(images[:-1], QUESTION, True))
            b = eval_request(runner, incremental(images, QUESTION))
            print(json.dumps(dict(row, prefix=a, last=b)), file=f, flush=True)
            times.setdefault(row["width"], []).append(
                (b["text"], b["elapsed"], b["cached"], b["tokens"])
            )
        for width, results in times.items():
            print(
                width,
                [r[0] for r in results],
                statistics.median(r[1] for r in results),
                {r[2:] for r in results},
            )
    print(power())


if __name__ == "__main__":
    if len(sys.argv) == 1 or sys.argv[1] == "mix":
        make(len(sys.argv) > 1)
    else:
        run(*sys.argv[1:])
