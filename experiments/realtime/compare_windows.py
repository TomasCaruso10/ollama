"""Mac-only causal visual prefix comparison. No labels in input."""

import base64
import hashlib
import json
import random
import sys

from bench import OUT, ask, power, server
from incremental import eval_request, incremental, runnerport
from next_token import QUESTION

# Each tuple specifies prefix ticks, tail ticks and the tail width.
# The two-frame case starts closer to the end to simulate a shorter
# one-frame prefill. It is a separate design, not a pure width ablation.
METHODS = {
    "three_one": ([-2, -1, 0], [6], 96),
    "two_two": ([-1, 0], [4, 6], 96),
    "two_two_64": ([-1, 0], [4, 6], 64),
    "one_three": ([0], [2, 4, 6], 64),
    "two_adj": ([-1, 0], [5, 6], 96),
    "two_adj_64": ([-1, 0], [5, 6], 64),
    "one_one": ([3], [6], 96),
    "one_one_64": ([3], [6], 64),
    "one_one_160": ([3], [6], 160),
    "one_one_long": ([0], [6], 96),
    "one_one_long_64": ([0], [6], 64),
    "one_one_400": ([2], [6], 96),
    "one_one_500": ([1], [6], 96),
    "pair96": ([3], [6], 96),
    "pair64": ([3], [6], 64),
    "pair96_close": ([4], [6], 96),
    "pair64_close": ([4], [6], 64),
}
RECENT = "Four frames in time order. Which direction is the ball moving in the last two frames? Answer only left or right."


def instruction(question, count):
    prompt = {"base": QUESTION, "recent": RECENT}[question]
    if count == 2:
        prompt = prompt.replace("four", "two").replace("Four", "Two")
    return prompt


def selection(method, case):
    a, b, width = METHODS[method]
    table = case["table"]
    start_width = width if method.startswith("pair") else 160
    return [table[f"{k}/{start_width}"] for k in a] + [table[f"{k}/{width}"] for k in b]


def run(binary, tag, dataset, question, *methods):
    data = json.loads((OUT / (dataset + ".input.json")).read_text())
    for key, value in data["pool"].items():
        assert hashlib.sha256(base64.b64decode(value, validate=True)).hexdigest() == key
    if not methods or len(set(methods)) != len(methods):
        raise ValueError("supply distinct methods")
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    cases = [(m, c) for c in data["cases"] for m in methods]
    random.Random(1223).shuffle(cases)
    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        runner = runnerport(tag)
        for i, (method, case) in enumerate(cases):
            a, b, _ = METHODS[method]
            keys = selection(method, case)
            prompt = instruction(question, len(a) + len(b))
            frames = [data["pool"][k] for k in keys]
            first = eval_request(runner, incremental(frames[: len(a)], prompt, True))
            assert "text" not in first and "token" not in first
            last = eval_request(runner, incremental(frames, prompt))
            print(
                json.dumps(
                    {
                        "uid": case["uid"],
                        "question": question,
                        "prompt": prompt,
                        "method": method,
                        "keys": keys,
                        "prefix": first,
                        "last": last,
                    }
                ),
                file=f,
                flush=True,
            )
            if i % 50 == 0:
                print(i, power(), flush=True)
                if "AC Power" not in power():
                    raise RuntimeError("AC required")
    print(len(cases))


if __name__ == "__main__":
    run(*sys.argv[1:])
