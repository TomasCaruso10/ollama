"""Minimal offline exhibit. All decisions and images come from verified sources."""

import base64
import json
import sys
from pathlib import Path

from PIL import Image

from desktop_audit import ensure
from desktop_cross_view import measure
from desktop_evidence import src_hash
from desktop_recovery_check import audit
from desktop_recovery_replay import SOURCES, check, pair, sha, trace


def build(base, target):
    paths = pair(base)
    answers = [check(base / ("revReplay" + k), k) for k in ("AB", "BA")]
    ensure(
        answers[0] == answers[1] == {"A": "DONE", "B": "KEY CTRL+A"}, "different probes"
    )
    scenes = []
    for path, source, expect in zip(
        [*paths, trace(base / "revSlipA/briefleft")],
        [*SOURCES, "revSlipA/briefleft"],
        ["49", "490", "94"],
        strict=True,
    ):
        folder = base / source
        report = audit(folder.parent)["items"][folder.name.removeprefix("brief")]
        saved = (folder / "home/Referencia.txt").read_text().strip()
        ensure(
            saved == expect and report["all"] == (expect != "490"), "incorrect outcome"
        )
        _, key, reply = path[-1]
        pixels = (folder / (key + ".jpg")).read_bytes()
        ensure(sha(pixels) == key, "image drift")
        scenes.append(
            {
                "frame": base64.b64encode(pixels).decode(),
                "hash": key,
                "reply": reply,
                "saved": saved,
            }
        )
    delta = measure(
        *(
            Image.open(base / source / (scene["hash"] + ".jpg"))
            for source, scene in zip(SOURCES, scenes[:2], strict=True)
        )
    )
    ensure(
        delta["pixels"] == 159 and delta["box"] == (31, 448, 48, 464),
        "different pixels",
    )
    template = Path(__file__).with_suffix(".html").read_text()
    js = template.split("<script>")[1].split("</script>")[0]
    page = template.replace("@SCRIPT@", src_hash(js.encode())).replace(
        "@DATA@", json.dumps(scenes).replace("<", "\\u003c")
    )
    with target.open("x") as f:
        f.write(page)
    print(target, target.stat().st_size)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
