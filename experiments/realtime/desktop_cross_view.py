"""Offline inspection of the crossed replay. No access to a running agent."""

import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

from desktop_audit import ensure
from desktop_cross import design
from desktop_cross_check import load
from desktop_evidence import src_hash
from desktop_reuse import sha


def measure(a, b):
    ensure(a.size == b.size and a.mode == b.mode == "RGB", "incompatible comparison")
    d = ImageChops.difference(a, b)
    box = d.getbbox()
    ensure(box, "identical views")
    mask = ImageChops.lighter(
        ImageChops.lighter(d.getchannel(0), d.getchannel(1)), d.getchannel(2)
    )
    nz = a.width * a.height - mask.histogram()[0]
    return {"box": box, "pixels": nz, "max": mask.getextrema()[1]}


def dataset(root):
    spec = design(root)
    answers = {
        k + t: load(root / ("xmasCross" + k + t), binary, t)
        for k, binary in (("A", "realtime24"), ("B", "realtime25"))
        for t in "PQ"
    }
    data = []
    pool = {}
    for index in (0, 2):
        pair = spec[index : index + 2]
        for p in pair:
            for view in p["views"]:
                image = (root / p["source"] / (view + ".jpg")).read_bytes()
                ensure(sha(image) == view, "JPEG changed")
                pool[view] = base64.b64encode(image).decode("ascii")
        a, b = [
            Image.open(io.BytesIO(base64.b64decode(pool[p["views"][1]]))).convert("RGB")
            for p in pair
        ]
        ensure(a.size == (800, 600), "expected original resolution")
        data.append(
            {
                "prompt": pair[0]["goal"],
                "frames": [p["views"] for p in pair],
                "replies": {k: [r[index], r[index + 1]] for k, r in answers.items()},
                **measure(a, b),
            }
        )
    return {"data": data, "pool": pool}


def build(root, dest):
    data = dataset(root)
    raw = (
        json.dumps(data, ensure_ascii=True, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    template = Path(__file__).with_suffix(".html").read_text()
    ensure(template.count("@DATA@") == template.count("@SCRIPT@") == 1, "bad template")
    code = template.split("<script>", 1)[1].split("</script>", 1)[0].encode()
    body = template.replace("@SCRIPT@", src_hash(code)).replace("@DATA@", raw)
    with dest.open("x") as out:
        out.write(body)
    print(len(data["pool"]), len(body.encode()), sha(body.encode()))


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
