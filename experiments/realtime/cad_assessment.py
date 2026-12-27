"""Ubuntu only: verify, pair and score previously isolated FreeCAD frames.

No new capture or connection to FreeCAD. Motion and labels never leave here.
"""

import base64
import hashlib
import io
import json
import random
import sys
from pathlib import Path

from audit import stats
from bench import OUT
from continuation import message_text
from PIL import Image

TASK = (
    "Mirando únicamente la última imagen, respondé con dos palabras en inglés "
    "y en minúsculas: acción vertical (up o down) y color de la pieza. "
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_source(folder, run):
    sums = {
        k: v
        for v, k in (
            line.strip().split(maxsplit=1)
            for line in (folder / "SHA256SUMS").read_text().splitlines()
        )
    }
    for filename in ("events", "capture.mjpg"):
        name = run + "/" + filename
        assert digest((folder / name).read_bytes()) == sums[name]
    trace = [
        json.loads(line) for line in (folder / run / "events").read_text().splitlines()
    ]
    assert trace[-1][1] == "finish"
    frames = []
    with (folder / run / "capture.mjpg").open("rb") as f:
        for t, k, *values in trace:
            if k != "jpeg":
                continue
            idx, _, _, count, sha = values
            im = f.read(count)
            assert idx == len(frames) and digest(im) == sha
            frames.append(im)
        assert not f.read()
    return frames


def left_color(data):
    img = Image.open(io.BytesIO(data)).convert("RGB")
    red, blue = [], []
    pixels = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, _, b = pixels[x, y]
            if r - b > 70:
                red.append(x)
            if b - r > 70:
                blue.append(x)
    assert min(len(red), len(blue)) > 250
    distance = sum(red) / len(red) - sum(blue) / len(blue)
    assert abs(distance) > img.width / 4
    return "red" if distance < 0 else "blue"


def opposite(color):
    return {"red": "blue", "blue": "red"}[color]


def make(folder, tag, width=160):
    rng = random.Random(22521)
    sources = [load_source(folder, run) for run in ("live02", "live03")]
    cases = []
    pool = {}
    for index in (6, 86, 166, 246):

        def key(k, i, index=index):
            raw = sources[k][index + i]
            frame = Image.open(io.BytesIO(raw))
            assert frame.size == (320, 240)
            if width != 320:
                stream = io.BytesIO()
                frame.resize((width, 3 * width // 4), Image.Resampling.LANCZOS).save(
                    stream, "JPEG", quality=93
                )
                raw = stream.getvalue()
            sha = digest(raw)
            pool[sha] = base64.b64encode(raw).decode()
            return sha

        for first in (0, 1):
            for last in (0, 1):
                keys = [key(first, 0), key(last, 5)]
                for op in ("Levantá", "Bajá"):
                    for side in ("izquierda", "derecha"):
                        cases.append(
                            {
                                "uid": f"{rng.getrandbits(64):016x}",
                                "keys": keys,
                                "question": TASK + f"{op} la pieza de la {side}.",
                            }
                        )
    rng.shuffle(cases)
    with (OUT / (tag + ".input.json")).open("x") as f:
        json.dump(
            {"cases": cases, "pool": pool}, f, ensure_ascii=False, separators=(",", ":")
        )
    print(len(cases), "cases", len(pool), "unique JPEGs")


def assess(tag, path):
    data = json.loads((OUT / (tag + ".input.json")).read_text())
    source = {c["uid"]: c for c in data["cases"]}
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    assert len(rows) == len(source) and set(source) == {r["uid"] for r in rows}
    colors = {}
    for key, content in data["pool"].items():
        raw = base64.b64decode(content, validate=True)
        assert digest(raw) == key
        colors[key] = left_color(raw)
    for row in rows:
        assert all(row[k] == v for k, v in source[row["uid"]].items())
        a, b = (colors[k] for k in row["keys"])
        row["switch"] = a != b
        verb = "up" if "Levantá" in row["question"] else "down"
        obj = b if "izquierda" in row["question"] else opposite(b)
        row["want"] = verb + " " + obj
        reg = row["regular"]
        inc = row["stepwise"]
        assert reg["tokens"] == inc["steps"][0]["tokens"]
        assert not {"text", "token", "message"}.intersection(inc["prefix"])
        for i, step in enumerate(inc["steps"]):
            assert step["tokens"] == reg["tokens"] + i
            complete = step["eos"] or message_text(step["message"]) is not None
            assert complete == (i == len(inc["steps"]) - 1 and inc["reason"] == "stop")
        if inc["reason"] == "stop":
            raw = inc["steps"][-1]["message"]
            visible = message_text(raw)
            assert inc["text"] == (raw if visible is None else visible)
    print(
        "equal completed",
        sum(
            r["regular"]["reason"] == r["stepwise"]["reason"] == "stop"
            and r["regular"]["text"] == r["stepwise"]["text"]
            for r in rows
        ),
        len(rows),
    )
    for fn in ("regular", "stepwise"):
        for changed in (False, True):
            part = [r for r in rows if r["switch"] == changed]
            assert len(part) == len(rows) // 2
            ok = [
                r
                for r in part
                if r[fn]["reason"] == "stop" and r[fn]["text"] == r["want"]
            ]
            print(
                fn,
                "swapped" if changed else "same",
                len(ok),
                len(part),
                "first",
                stats([r[fn]["first"] for r in part if r[fn]["first"] is not None]),
                "total",
                stats([r[fn]["total"] for r in part]),
            )
        print("length limit", sum(r[fn]["reason"] == "length" for r in rows))
    print("tail", stats([r["stepwise"]["tail"] for r in rows]))
    print(
        "full prefix",
        sum(
            r["stepwise"]["steps"][0]["cached"] >= r["stepwise"]["prefix"]["tokens"]
            for r in rows
        ),
    )
    print(
        "every step reused",
        sum(
            all(
                b["cached"] >= a["tokens"]
                for a, b in zip(
                    r["stepwise"]["steps"], r["stepwise"]["steps"][1:], strict=False
                )
            )
            for r in rows
        ),
    )


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
    else:
        assess(sys.argv[2], sys.argv[3])
