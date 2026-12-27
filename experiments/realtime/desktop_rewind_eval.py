"""Test public recall after a retraction, not the GUI. Offline scoring only.

Same executable and warmup, two feature negotiation settings. Each three-call
trial offers its first answer as confirmed in the protocol harness regardless
of correctness. No actuator is attached; this is not a saved-file metric.
"""

import json
import random
import statistics
import sys

from bench import OUT, ask, power, server
from desktop_groupmatch import digest, encode, require
from desktop_latecancel import sample
from desktop_retention import QUESTION, SIZE, samples
from desktop_session import VisualSession
from direct import runnerport

BLOCKS = ("A", "B", "C", "D")
ORDER = ("active", "crossed", "offered", "offered", "crossed", "active")


def inputs(dataset, block):
    require(block in BLOCKS, "bad block")
    # Reuse every checked JPEG, but only send start, pause and ready.
    samples(dataset, 1, ["anchor"], 57182)
    require(len(dataset["starts"]) == 12, "wrong dataset")
    offset = 0 if block in "AB" else 6
    seq = [
        [[dataset["wait"][1], s, dataset["wait"][0], dataset["ready"]], QUESTION, SIZE]
        for s in dataset["starts"][offset : offset + 6]
    ]
    return {"images": dataset["views"], "seq": seq}


def run(tag, binary, batch, block):
    require("AC Power" in power(), "requires AC")
    raw = (OUT / (batch + ".input.json")).read_bytes()
    data = inputs(json.loads(raw), block)
    rewind = block in "BC"
    path = OUT / "xmas" / (tag + ".retraction.jsonl")
    with path.open("xb") as out, server(binary, tag, 32 << 20) as api:
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(
            runnerport(tag), endpoint="converse", timeout=120, rewind=rewind
        )
        try:
            require(link.can_rewind is rewind, "rewind negotiation")
            for i, mode in enumerate(ORDER):
                require("AC Power" in power(), "lost AC")
                link.send("forget")
                require(link.receive()["event"] == "forgotten", "missing fence")
                row = sample(link, data, mode, i)
                out.write(
                    encode(
                        dict(
                            binary=binary,
                            batch=digest(raw),
                            block=block,
                            prompt=digest(QUESTION.encode()),
                            **row,
                        )
                    )
                    + b"\n"
                )
                out.flush()
        except BaseException:
            link.close(abort=True)
            raise
        link.close()
    print(tag, digest(path.read_bytes()))


def check(row, expected, mode, index, key, block):
    first = 3 * index + 1
    a, b, c = row["results"]
    rewind = block in "BC"
    require(
        row["block"] == block
        and row["seq"] == index
        and row["mode"] == mode
        and row["sha"] == expected
        and row["prompt"] == digest(QUESTION.encode()),
        "inputs",
    )
    require(
        row["acks"] == 1 and row["first"] == first and row["rewind"] is rewind, "fence"
    )
    prior = [[first, first]]
    require(
        a[0] == "stop" and not a[2] and c[2] == (prior if rewind else []), "history"
    )
    if mode == "offered":
        require(b[0] == "stop" and b[2] == prior, "missing offer")
    else:
        require(b == ["cancelled", None, None], "leaked offer")
    require(
        (c[0] == "stop" and isinstance(c[1], str))
        or (c[0] == "length" and c[1] is None),
        "completion",
    )
    wait = a[1].strip() == "WAIT"
    correct = wait and c[0] == "stop" and c[1].strip() == "TYPE " + key
    return {
        "mode": mode,
        "rewind": rewind,
        "source": expected[0],
        "wait": wait,
        "answer": c[1],
        "ended": c[0],
        "exact": correct,
        "seconds": row["elapsed"],
        "tokens": row["tokens"],
    }


def audit(name, batch):
    raw = (OUT / (batch + ".input.json")).read_bytes()
    data = json.loads(raw)
    labels = json.loads((OUT / "xmas" / batch / "key.json").read_text())
    keys = list(map(str, random.Random(labels["seed"]).sample(range(1000, 10000), 12)))
    require(
        labels["labels"] == dict(zip(data["starts"], keys, strict=True))
        and data["ready"] == labels["ready"],
        "labels",
    )
    rows = []
    bins = set()
    for block in BLOCKS:
        info = inputs(data, block)
        path = OUT / "xmas" / (name + block + ".retraction.jsonl")
        values = [json.loads(line) for line in path.read_text().splitlines()]
        for i, (mode, row) in enumerate(zip(ORDER, values, strict=True)):
            require(row["batch"] == digest(raw), "batch")
            bins.add(row["binary"])
            expected = info["seq"][i][0][1:]
            rows.append(
                check(row, expected, mode, i, labels["labels"][expected[0]], block)
            )
    require(len(bins) == 1, "binary changed")
    for rewind in (False, True):
        arm = [r for r in rows if r["rewind"] == rewind]
        require(
            len(arm) == 12 and {r["source"] for r in arm} == set(data["starts"]), "pair"
        )
        print(
            "rewind",
            rewind,
            "eligible",
            sum(r["wait"] for r in arm),
            "exact",
            sum(r["exact"] for r in arm),
            "limits",
            sum(r["ended"] == "length" for r in arm),
            "three calls p50",
            round(statistics.median(r["seconds"] for r in arm), 2),
            {
                m: sum(r["exact"] for r in arm if r["mode"] == m)
                for m in sorted(set(ORDER))
            },
        )
    (OUT / "xmas" / (name + ".retraction.json")).write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    {"run": run, "audit": audit}[sys.argv[1]](*sys.argv[2:])
