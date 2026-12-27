"""Compare the same prepared requests in both orders. No virtual input here."""

import base64
import hashlib
import json
import random
import sys
import time
from pathlib import Path

from bench import OUT, ask, power, server
from desktop_node import Inkling
from direct import runnerport


def make(root, tag):
    data = {"pool": {}, "queries": []}
    for path in sorted(Path(root).glob("*/events.jsonl")):
        frames = {}
        for ln in path.read_text().splitlines():
            _, ev, p = json.loads(ln)
            if ev == "frame":
                frames[p["idx"]] = p["sha"]
            if ev == "ask":
                key = frames[p["idx"]]
                data["pool"][key] = base64.b64encode(
                    (path.parent / (key + ".jpg")).read_bytes()
                ).decode()
                data["queries"].append([key, p])
    with (OUT / (tag + ".input.json")).open("x") as out:
        json.dump(data, out)
    print(len(data["pool"]), len(data["queries"]))


def run(tag, binary, batch, *modes):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    for sha, jpeg in data["pool"].items():
        if hashlib.sha256(base64.b64decode(jpeg, validate=True)).hexdigest() != sha:
            raise ValueError("hash")
    jobs = list(enumerate(data["queries"]))
    random.Random(24811).shuffle(jobs)
    with (
        server(binary, tag, 32 << 20) as port,
        (OUT / (tag + ".jsonl")).open("x") as out,
    ):
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        runner = runnerport(tag)
        for j, (idx, (key, q)) in enumerate(jobs):
            for mode in modes if j % 2 == 0 else modes[::-1]:
                stats = []
                t = time.monotonic()
                result = Inkling(runner, mode).run(
                    q, data["pool"][key], lambda: True, stats.append
                )
                dt = time.monotonic() - t
                row = {
                    "id": idx,
                    "sha": key,
                    "mode": mode,
                    "text": result["text"],
                    "reason": result["reason"],
                    "time": dt,
                    "stats": [
                        {k: v for k, v in step.items() if k not in ("message", "text")}
                        for step in stats
                    ],
                }
                print(json.dumps(row), file=out, flush=True)
    print(tag, len(jobs), modes)


if __name__ == "__main__":
    {"make": make, "run": run}[sys.argv[1]](*sys.argv[2:])
