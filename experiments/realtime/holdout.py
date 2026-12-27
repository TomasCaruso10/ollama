"""Build synthetic blind inputs and score last-movement tests offline.

The Mac receives only an anonymous frame pool and its ordered indices.
The move label is never sent; offline evaluation decodes actual pixels.
"""

import argparse
import base64
import hashlib
import io
import json
import random
from pathlib import Path

from bench import OUT


def encode(x, y, width, color):
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (160, 120), (69, 76, 86))
    ImageDraw.Draw(image).ellipse((x - 9, y - 9, x + 9, y + 9), fill=color)
    if width != 160:
        image = image.resize((width, width * 3 // 4), Image.Resampling.LANCZOS)
    b = io.BytesIO()
    image.save(b, format="JPEG", quality=93)
    return b.getvalue()


def make(tag, seed, pairs):
    rng = random.Random(seed)
    stimuli = []
    annotations = {}
    pool = {}
    for group in range(pairs):
        # Time 0 is the start of prefill; tick 6 is the late observation.
        # A randomized start and palette prevents position or color giving
        # away direction. Mirror velocities around a common endpoint.
        x = rng.randint(63, 96)
        y = rng.randint(30, 89)
        speed = rng.randint(4, 6)
        color = (255, rng.randint(145, 246), rng.randint(5, 32))
        turn = rng.choice([None, -1, 1, 2, 3, 4, 5])
        for sign in (-1, 1):
            offsets = {6: 0}
            for i in range(5, -4, -1):
                slope = -sign if turn is not None and i < turn else sign
                offsets[i] = offsets[i + 1] - speed * slope
            uid = f"{rng.getrandbits(64):016x}"
            table = {}
            for i, offset in offsets.items():
                for w in (160, 96, 64):
                    raw = encode(x + offset, y, w, color)
                    key = hashlib.sha256(raw).hexdigest()
                    pool[key] = base64.b64encode(raw).decode()
                    table[f"{i}/{w}"] = key
            stimuli.append({"uid": uid, "table": table})
            annotations[uid] = {
                "group": group,
                "turn": turn,
                "sign": sign,
                "speed": speed,
            }
    rng.shuffle(stimuli)
    for suffix, data in [
        ("input", {"cases": stimuli, "pool": pool}),
        ("labels", annotations),
    ]:
        with (OUT / (tag + "." + suffix + ".json")).open("x") as f:
            json.dump(data, f, separators=(",", ":"))


def analyze(labels, data, records):
    from audit import stats
    from compare_windows import METHODS, instruction, selection
    from diagnostics import center

    assert __debug__ and records
    assert len({r["question"] for r in records}) == 1
    for key, value in data["pool"].items():
        raw = base64.b64decode(value, validate=True)
        assert hashlib.sha256(raw).hexdigest() == key
    cases = {case["uid"]: case for case in data["cases"]}
    assert len(cases) == len(data["cases"]) and set(cases) == set(labels)
    groups = {}
    for uid, label in labels.items():
        groups.setdefault(label["group"], []).append(uid)
    for pair in groups.values():
        assert len(pair) == 2
        a, b = pair
        assert labels[a]["sign"] == -labels[b]["sign"]
        for width in (160, 96, 64):
            key = f"6/{width}"
            assert cases[a]["table"][key] == cases[b]["table"][key]
    actual = {}
    for case in data["cases"]:

        def x(t, record=case):
            raw = base64.b64decode(data["pool"][record["table"][f"{t}/160"]])
            return center(raw)

        uid = case["uid"]
        actual[uid] = "right" if x(6) > x(5) else "left"
        assert actual[uid] == ("right" if labels[uid]["sign"] > 0 else "left")
    for r in records:
        uid = r["uid"]
        keys = selection(r["method"], cases[uid])
        assert r["keys"] == keys
        assert r["prompt"] == instruction(r["question"], len(keys))
        assert not {"text", "token"}.intersection(r["prefix"])
        assert 0 <= r["last"]["cached"] <= r["last"]["tokens"]
        assert all(r[stage]["elapsed"] > 0 for stage in ("prefix", "last"))
        assert "text" in r["last"] and "token" in r["last"]
    summary = {}
    for method in sorted({r["method"] for r in records}):
        rows = [r for r in records if r["method"] == method]
        assert len(rows) == len(labels) and {r["uid"] for r in rows} == set(labels)

        def result(group, rows=rows):
            selected = [r for r in rows if group(labels[r["uid"]])]
            return [
                sum(actual[r["uid"]] == r["last"]["text"] for r in selected),
                len(selected),
            ]

        by_id = {r["uid"]: r for r in rows}
        early, late, _ = METHODS[method]
        recent = early + late

        def tied(uid, recent=recent):
            table = cases[uid]["table"]
            return table[f"{recent[-2]}/160"] == table[f"{recent[-1]}/160"]

        pairs_ok = sum(
            all(by_id[uid]["last"]["text"] == actual[uid] for uid in ids)
            for ids in groups.values()
        )
        summary[method] = {
            "pairs": [pairs_ok, len(groups)],
            "full_prefix": sum(
                r["last"]["cached"] >= r["prefix"]["tokens"] for r in rows
            ),
            "ties": sum(tied(uid) for uid in by_id),
            "all": result(lambda _: True),
            "straight": result(lambda x: x["turn"] is None),
            "early_turn": result(lambda x: x["turn"] is not None and x["turn"] < 4),
            "late_turn": result(lambda x: x["turn"] is not None and x["turn"] >= 4),
            "last_ms": stats([r["last"]["elapsed"] for r in rows]),
            "prefix_ms": stats([r["prefix"]["elapsed"] for r in rows]),
            "tokens": sorted({r["last"]["tokens"] - r["last"]["cached"] for r in rows}),
        }
    return summary


def score(tag, path):
    labels = json.loads((OUT / (tag + ".labels.json")).read_text())
    data = json.loads((OUT / (tag + ".input.json")).read_text())
    records = [json.loads(line) for line in Path(path).read_text().splitlines()]
    print(json.dumps(analyze(labels, data, records), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--pairs", type=int, default=24)
    parser.add_argument("--score")
    args = parser.parse_args()
    if args.score:
        score(args.tag, args.score)
    else:
        if args.seed is None:
            parser.error("supply seed or --score")
        make(args.tag, args.seed, args.pairs)
