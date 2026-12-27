"""Offline coordinate calibration. Labels never cross the wire."""

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

from bench import OUT


def points():
    for j, (y, keys) in enumerate(
        [(288, "789*"), (320, "456-"), (352, "123+"), (384, "0.")]
    ):
        for i, k in enumerate(keys):
            x = round((128 + 136 * i) * 0.8)
            label = {
                "*": "multiply",
                "-": "subtract",
                "+": "add",
                ".": "decimal point",
            }.get(k, k)
            yield (
                "sum",
                label,
                (x - 49, round(y * 1.2) - 16, x + 49, round(y * 1.2) + 16),
            )
    yield "sum", "equals", (486, 404, 588, 477)
    yield "sum", "clear C", (53, 290, 148, 324)
    yield "rename", "lago.txt", (199, 60, 274, 165)
    yield "rename", "mora.txt", (351, 60, 424, 165)
    yield "rename", "main menu (three horizontal lines)", (124, 5, 138, 37)
    yield "rename", "search (magnifying glass in the sidebar)", (8, 5, 33, 37)


def make(root, tag):
    from PIL import Image

    pool = {}
    queries = []
    boxes = []
    for case, label, box in points():
        image = Image.open(Path(root) / case / "initial.png").resize((640, 480))
        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=91)
        sha = hashlib.sha256(buf.getvalue()).hexdigest()
        pool[sha] = base64.b64encode(buf.getvalue()).decode()
        queries.append([sha, {"goal": label, "past": [], "size": [640, 480]}])
        boxes.append([case, label, box])
    for suffix, value in [
        ("input", {"pool": pool, "queries": queries}),
        ("boxes", boxes),
    ]:
        with (OUT / f"{tag}.{suffix}.json").open("x") as f:
            json.dump(value, f)


def score(tag, results):
    boxes = json.loads((OUT / (tag + ".boxes.json")).read_text())
    modes = {}
    for line in Path(results).read_text().splitlines():
        p = json.loads(line)
        mode = p["mode"]
        case, label, (l, t, r, b) = boxes[p["id"]]
        x, y = -1, -1
        raw = p.get("text") or ""
        import re

        m = re.fullmatch(r"(?:CLICK )?([0-9]{1,4})[ ,]+([0-9]{1,4})", raw.strip())
        if m:
            x, y = map(int, m.groups())
            if mode.endswith("unit"):
                x, y = x * 0.64, y * 0.48
        ok = l <= x <= r and t <= y <= b
        modes.setdefault(mode, []).append((case, label, ok, raw))
    for mode, rows in modes.items():
        print(
            mode,
            sum(int(p[2]) for p in rows),
            len(rows),
            [(p[1], p[3]) for p in rows if not p[2]][:10],
        )


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]](*sys.argv[2:])
