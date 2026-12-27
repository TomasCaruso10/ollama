"""Blind final-frame probes with real editor images, no actuator, labels on Linux only."""

import base64
import hashlib
import io
import json
import random
import statistics
import sys

from bench import OUT, ask, power, server
from desktop_bind import Bind
from desktop_node import Inkling, question
from direct import runnerport

PROBE = {
    "goal": "Transcribí los cuatro dígitos de la primera línea de la nota actual con una sola acción TYPE. Sin comillas.",
    "past": [],
    "size": [640, 480],
}


def generate(tag, count="12"):
    from desktop_lab import guest

    count = int(count)
    root = OUT / "xmas" / tag
    root.mkdir(mode=0o700)
    rng = random.Random(234112)
    samples = rng.sample(range(1000, 10000), count)
    pool, labels = {}, {}
    for i, digits in enumerate(samples):
        with guest(root / f"screen{i:02}", "text", {"note.txt": f"{digits}\n"}) as desk:
            buf = io.BytesIO()
            desk.image().resize(PROBE["size"]).save(buf, format="JPEG", quality=91)
            sha = hashlib.sha256(buf.getvalue()).hexdigest()
            if sha in pool:
                raise RuntimeError("two fixture screens are identical")
            pool[sha] = base64.b64encode(buf.getvalue()).decode()
            labels[sha] = f"TYPE {digits}"
    keys = list(pool)
    jobs = [
        (key, keys[(i + off) % count])
        for i, key in enumerate(keys)
        for off in (0, 1, 5)
    ]
    rng.shuffle(jobs)
    with (root / "labels.json").open("x") as out:
        json.dump(labels, out)
    with (OUT / (tag + ".input.json")).open("x") as out:
        json.dump({"views": pool, "pairs": jobs}, out)
    print(len(pool), len(jobs))


def geometry(source, tag, width):
    """Resize all pixels identically; never crop by location or use the answer as a prompt."""
    from PIL import Image

    old = json.loads((OUT / (source + ".input.json")).read_text())
    root = OUT / "xmas" / source
    oldlabels = json.loads((root / "labels.json").read_text())
    dest = OUT / "xmas" / tag
    dest.mkdir(mode=0o700)
    pool, labels, mapping = {}, {}, {}
    width = int(width)
    size = [width, width * 3 // 4]
    for oldkey, path in zip(
        old["views"], sorted(root.glob("screen*/initial.png")), strict=True
    ):
        # Check correspondence with the original stimuli from the generator.
        actual = (path.parent / "home/work/note.txt").read_text().strip()
        if oldlabels[oldkey] != "TYPE " + actual:
            raise ValueError("fixture label mismatch")
        buf = io.BytesIO()
        with Image.open(path) as image:
            img = image.resize(size, Image.Resampling.LANCZOS)
            img.save(buf, format="JPEG", quality=91)
        sha = hashlib.sha256(buf.getvalue()).hexdigest()
        mapping[oldkey] = sha
        pool[sha] = base64.b64encode(buf.getvalue()).decode()
        labels[sha] = oldlabels[oldkey]
    pairs = [[mapping[a], mapping[b]] for a, b in old["pairs"]]
    if len(pool) != len(oldlabels):
        raise ValueError("duplicate screen")
    (dest / "labels.json").write_text(json.dumps(labels))
    with (OUT / (tag + ".input.json")).open("x") as f:
        json.dump({"views": pool, "pairs": pairs, "size": size}, f)
    print(tag, len(labels), len(pairs))


def evaluate(tag, binary, batch):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    inputs = json.loads((OUT / (batch + ".input.json")).read_text())
    pool = inputs["views"]
    probe = dict(PROBE, size=inputs.get("size", PROBE["size"]))
    for sha, encoded in pool.items():
        if hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() != sha:
            raise ValueError("corrupt fixture")
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as out,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        port = runnerport(tag)
        join = Bind(port, question)
        single = Inkling(port, "stream-plain")
        for i, (old, new) in enumerate(inputs["pairs"]):
            for name in ["last", "both"] if i % 2 else ["both", "last"]:
                # The ready callback is invoked only after prefill, as in the live adapter.
                staged, steps = [], []

                def fresh(_, stats, staged=staged, new=new):
                    staged.append(stats)
                    return pool[new]

                if name == "both":
                    res = join.bind(probe, pool[old], fresh, lambda: True, steps.append)
                else:
                    res = single.run(probe, pool[new], lambda: True, steps.append)
                print(
                    json.dumps(
                        {
                            "id": i,
                            "old": old,
                            "new": new,
                            "mode": name,
                            "prepare": staged,
                            "cached": steps[0]["cached"],
                            **res,
                        }
                    ),
                    file=out,
                    flush=True,
                )
    print("Closed", len(inputs["pairs"]))


def score(tag, batch):
    labels = json.loads((OUT / "xmas" / batch / "labels.json").read_text())
    jobs = json.loads((OUT / (batch + ".input.json")).read_text())["pairs"]
    rows = [json.loads(s) for s in (OUT / (tag + ".jsonl")).read_text().splitlines()]
    if len(rows) != 2 * len(jobs) or len({(x["id"], x["mode"]) for x in rows}) != len(
        rows
    ):
        raise ValueError("partial or duplicate records")
    for r in rows:
        if [r["old"], r["new"]] != jobs[r["id"]]:
            raise ValueError("mismatched images")
        r["valid"] = r["reason"] == "stop" and r["text"] == labels[r["new"]]
    prepared = [r for r in rows if r["mode"] == "both"]
    print(
        "Full prefix hits",
        sum(r["cached"] >= r["prepare"][0]["tokens"] for r in prepared),
        len(prepared),
        "median prepare",
        statistics.median(r["prepare"][0]["elapsed"] for r in prepared),
    )
    for mode in ("last", "both"):
        for change in (False, True):
            subset = [
                r
                for r in rows
                if r["mode"] == mode and (r["old"] != r["new"]) == change
            ]
            wrong = [(r["text"], labels[r["new"]]) for r in subset if not r["valid"]]
            pairs = [sum(r["valid"] for r in subset if r["old"] == k) for k in labels]
            print(
                mode,
                change,
                len(subset) - len(wrong),
                len(subset),
                "copied old",
                sum(r["text"] == labels[r["old"]] for r in subset),
                "both",
                pairs.count(2),
                "misses",
                wrong[:3],
            )


if __name__ == "__main__":
    {"generate": generate, "evaluate": evaluate, "score": score, "geometry": geometry}[
        sys.argv[1]
    ](*sys.argv[2:])
