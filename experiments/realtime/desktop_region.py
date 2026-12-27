"""Desktop deltas: full baseline followed by an explicitly positioned update.

No app, task, label or model-specific feature is used in choose_region. The
plan is created in Ubuntu; the Mac receives just JPEGs, positions and queries.
"""

import base64
import hashlib
import io
import json
import random
import statistics
import sys
import time

from bench import OUT, ask, power, server
from continuation import BOUNDARIES
from desktop_node import question
from desktop_refresh import PROBE
from desktop_session import VisualSession
from desktop_stream import read_steps
from direct import runnerport
from incremental import incremental

CLOCK = time.monotonic
SCALES = {"patch": (160, 112), "wide": (320, 192)}
MODES = ("full", *SCALES)
GUIDE = "The first screenshot is the earlier screen. The second image replaces pixels in that screen. Follow the current screen, not the old one.\n"


def choose_region(first, latest, minimum):
    """Return full-screen coordinates, including at least 24px of context when available."""
    from PIL import ImageChops

    if first.size != latest.size:
        raise ValueError("size change")
    bands = ImageChops.difference(first, latest).split()
    diff = ImageChops.lighter(ImageChops.lighter(bands[0], bands[1]), bands[2])
    box = diff.point([0] * 42 + [255] * 214).getbbox()
    if not box:
        return None

    def span(left, right, at_least, limit):
        size = min(limit, max(at_least, ((right - left + 48 + 15) // 16) * 16))
        start = min(max(0, (left + right - size) // 2), limit - size)
        return start, start + size

    x, r = span(box[0], box[2], minimum[0], first.width)
    y, b = span(box[1], box[3], minimum[1], first.height)
    return x, y, r, b


def variant(before, after, mode):
    from desktop_scene import pixels

    if mode == "full":
        image = pixels(after)
        return (0, 0, image.width, image.height), after
    src, dest = pixels(before), pixels(after)
    box = choose_region(src, dest, SCALES[mode])
    if not box:
        return None, None
    if box == (0, 0, *dest.size):
        return box, after
    buf = io.BytesIO()
    dest.crop(box).save(buf, format="JPEG", quality=95, subsampling=0)
    return box, buf.getvalue()


def generate(batch, tag):
    source = json.loads((OUT / (batch + ".input.json")).read_text())
    pool = dict(source["views"])
    work = []
    fees = []
    for i, (old, new) in enumerate(source["pairs"]):
        if old == new:
            continue
        a, b = [base64.b64decode(pool[key], validate=True) for key in (old, new)]
        for mode in MODES:
            start = CLOCK()
            box, raw = variant(a, b, mode)
            if not box:
                raise ValueError("unresolved difference")
            key = hashlib.sha256(raw).hexdigest()
            pool[key] = base64.b64encode(raw).decode()
            fees.append(CLOCK() - start)
            work.append([i, mode, old, new, box, key])
    random.Random(19017).shuffle(work)
    with (OUT / (tag + ".input.json")).open("x") as f:
        json.dump({"size": source["size"], "jobs": work, "pool": pool}, f)
    print(
        len(pool),
        "files",
        len(work),
        "runs; host pipeline p50 ms",
        round(statistics.median(fees) * 1000, 2),
    )


def make_request(image, patch, box, text):
    """Keep an exact baseline and expose where the new pixels belong."""
    pre = incremental([image], GUIDE + text, True)
    full = incremental([image, patch], GUIDE + text)
    x, y, r, b = box
    message = f"Latest screen update: replace rectangle x={x}, y={y}, width={r - x}, height={b - y}. The next image supersedes that region."
    helper = "<|message_user|><|content_text|>" + message + "<|end_message|>"
    base = pre["Prompt"]
    if not full["Prompt"].startswith(base) or pre["Media"] != full["Media"][:1]:
        raise ValueError("prefix drift")
    full["Prompt"] = base + helper + full["Prompt"][len(base) :]
    full["Media"][1]["tag_offsets"][0] += len(helper.encode())
    return pre, dict(full, stream_steps=30, stop=[*BOUNDARIES, "\n"])


def run(tag, binary, batch):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    q = question(dict(PROBE, size=data["size"]))
    pool = data["pool"]
    for k, s in pool.items():
        if hashlib.sha256(base64.b64decode(s, validate=True)).hexdigest() != k:
            raise ValueError("corrupt image")
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as log,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(runnerport(tag))
        try:
            for row in data["jobs"]:
                _, _, old, _, box, key = row
                pre, prompt = make_request(pool[old], pool[key], box, q)
                begin = CLOCK()
                stage = link.exchange(pre, lambda: True)[0]
                if "token" in stage or "message" in stage:
                    raise ValueError("sampled before update")
                after = CLOCK()
                steps = link.exchange(prompt, lambda: True)
                end = CLOCK()
                answer = read_steps(
                    map(json.dumps, steps), lambda: True, lambda r: None, 30, True
                )
                print(
                    json.dumps(
                        {
                            "data": row,
                            "prepare": after - begin,
                            "tail": end - after,
                            "prefix": stage["tokens"],
                            "warm": stage["cached"],
                            "retained": steps[0]["cached"],
                            "total_tokens": steps[0]["tokens"],
                            "steps": len(steps),
                            **answer,
                        }
                    ),
                    file=log,
                    flush=True,
                )
        finally:
            link.close()
    print(tag, len(data["jobs"]))


def score(tag, batch, source):
    metadata = json.loads((OUT / (batch + ".input.json")).read_text())
    imgs = json.loads((OUT / (source + ".input.json")).read_text())
    truth = json.loads((OUT / "xmas" / source / "labels.json").read_text())
    rows = [json.loads(r) for r in (OUT / (tag + ".jsonl")).read_text().splitlines()]
    if [r["data"] for r in rows] != metadata["jobs"] or len(rows) != sum(
        1 for a, b in imgs["pairs"] if a != b
    ) * len(MODES):
        raise ValueError("incomplete region trial")
    keys = set()
    for r in rows:
        i, method, old, new, box, key = r["data"]
        if imgs["pairs"][i] != [old, new] or (i, method) in keys:
            raise ValueError("bad region pair")
        keys.add((i, method))
        rect, data = variant(
            *(base64.b64decode(imgs["views"][j]) for j in [old, new]), method
        )
        if list(rect) != box or hashlib.sha256(data).hexdigest() != key:
            raise ValueError("wrong image")
        r["correct"] = r["reason"] == "stop" and r["text"] == truth[new]
        r["old"] = r["text"] == truth[old]
    for mode in MODES:
        group = [r for r in rows if r["data"][1] == mode]
        print(
            mode,
            len(group),
            sum(r["correct"] for r in group),
            "correct",
            sum(r["old"] for r in group),
            "old",
            sum(r["retained"] >= r["prefix"] for r in group),
            "full prefix",
            round(1000 * statistics.median(r["tail"] for r in group), 1),
            "p50 ms",
            round(statistics.median(r["total_tokens"] - r["retained"] for r in group)),
            "remaining tokens",
        )
        print("sample failures", [r["text"] for r in group if not r["correct"]][:3])


if __name__ == "__main__":
    {"generate": generate, "run": run, "score": score}[sys.argv[1]](*sys.argv[2:])
