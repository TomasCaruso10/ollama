"""Controlled endpoint comparison. Recreate the model load and query order for each mode."""

import json
import statistics
import sys
from pathlib import Path


def pairs(left, right):
    def read(path):
        return [json.loads(s) for s in Path(path).read_text().splitlines()]

    a, b = read(left), read(right)
    if (
        not a
        or len({p["id"] for p in a}) != len(a)
        or [(p["id"], p["sha"]) for p in a] != [(p["id"], p["sha"]) for p in b]
    ):
        raise ValueError("inputs differ")
    rows = []

    def tokens(p):
        return [step["token"] for step in p["stats"]]

    def cache(p):
        return [step["cached"] for step in p["stats"]]

    def preparation(p):
        return sum(step["prepare_us"] for step in p["stats"]) / 1000

    for x, y in zip(a, b, strict=True):
        rows.append(
            {
                "id": x["id"],
                "text": x["text"] == y["text"] and x["reason"] == y["reason"],
                "ids": tokens(x) == tokens(y),
                "cache": cache(x) == cache(y),
                "prep_ms": [preparation(x), preparation(y)],
                "seconds": [x["time"], y["time"]],
            }
        )
    return {
        "pairs": len(rows),
        "same_text": sum(p["text"] for p in rows),
        "same_ids": sum(p["ids"] for p in rows),
        "same_cache": sum(p["cache"] for p in rows),
        "prep_ms": [sum(p["prep_ms"][i] for p in rows) for i in range(2)],
        "p50_ms": [
            statistics.median(p["seconds"][i] * 1000 for p in rows) for i in range(2)
        ],
        "median_paired_saving_ms": statistics.median(
            (p["seconds"][0] - p["seconds"][1]) * 1000 for p in rows
        ),
        "differences": [p for p in rows if not (p["ids"] and p["text"] and p["cache"])],
    }


if __name__ == "__main__":
    print(json.dumps(pairs(*sys.argv[1:]), indent=1))
