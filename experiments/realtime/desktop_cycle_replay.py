"""Offline liveness experiment: one continuing request of fixed service time.
An opportunity to deliver is *not* a model answer, success, or actual input.
The camera trace stays unchanged. No provider, disk writes to tasks or X11.
"""

import hashlib
import io
import itertools
import json
import random
import sys
from pathlib import Path

from PIL import Image

from desktop_audit import ensure
from desktop_baton_replay import checksum, files
from desktop_cadence import Cadence
from desktop_cycle import Cycle
from desktop_scene import Scene, delta, pixels

MODES = {"renew": Scene, "align": Cadence, "cycle": Cycle}
DELAYS = (1.25, 4.5, 10.0)


def fixed(number):
    # Constant images only, for scheduling provenance, never model accuracy.
    seq = random.Random(82411 + number)
    pictures = []
    for c in ("red", "green", "blue", "black", "white")[:number]:
        b = io.BytesIO()
        Image.new("RGB", (160, 120), c).save(b, "JPEG")
        raw = b.getvalue()
        pictures.append((checksum(raw), raw))
    frames = []
    cursor = 0
    while len(frames) < 900:
        for _ in range(seq.choice([3, 4, 4, 5])):
            frames.append((len(frames) / 10, *pictures[cursor]))
        cursor = (cursor + 1) % number
    return frames[:900]


def archive(base, meta, case):
    path = base / "xmasBlinkOff" / case
    proof = meta["runs"]["xmasBlinkOff"]["cases"][case]
    ensure(proof["status"] == "verified", "unverified scene")
    frames = []
    pool = {}
    for _, event, p in files(path, proof):
        if event != "frame":
            continue
        key = p["sha"]
        if key not in pool:
            raw = (path / (key + ".jpg")).read_bytes()
            ensure(checksum(raw) == key, "source changed")
            pool[key] = raw
        frames.append((p["captured"], key, pool[key]))
    return frames


def first(camera, model_time, policy):
    observer = MODES[policy]()
    start, base, raw = camera[0]
    observer.start(1, base, raw)
    launched = start
    cuts = 0
    for i, (at, sha, image) in enumerate(camera[1:], 2):
        if observer.change(i, sha, image, at):
            observer.start(i, sha, image)
            launched = at
            cuts += 1
            continue
        if at > launched + model_time and getattr(observer, "ready", True):
            origin, src, before = observer.origin
            diff = delta(before, pixels(image))
            ensure(
                diff < max(24, round(before.width * before.height * 0.00015)),
                "misaligned opportunity",
            )
            return {
                "cuts": cuts,
                "first_s": round(at - start, 3),
                "from_frame": origin,
                "check": i,
                "held_ms": round((at - launched - model_time) * 1000, 1),
                "byte_match": src == sha,
                "changed": diff,
            }
    return {"cuts": cuts, "first_s": None}


def replay(catalog):
    catalog = Path(catalog)
    data = catalog.read_bytes()
    expected = checksum(data)
    ensure(catalog.name == "catalog-" + expected[:16] + ".json", "incorrect snapshot")
    meta = json.loads(data)
    controls = {
        f"recorded-{c}": archive(catalog.parent, meta, c) for c in ("pulse", "flicker")
    }
    controls.update({f"constant-cards-{i}": fixed(i) for i in (2, 3, 4, 5)})
    result = {
        "source": expected,
        "scope": "time to possible dispatch; no actual input",
        "scenes": {},
    }
    for name, camera in controls.items():
        ensure(all(a[0] < b[0] for a, b in itertools.pairwise(camera)), "clock error")
        fingerprint = hashlib.sha256(
            json.dumps([[t, sha] for t, sha, _ in camera]).encode()
        ).hexdigest()
        trials = {k: [first(camera, x, k) for x in DELAYS] for k in MODES}
        result["scenes"][name] = {
            "sha": fingerprint,
            "n": len(camera),
            "seconds": round(camera[-1][0] - camera[0][0], 3),
            "delays": DELAYS,
            "trials": trials,
        }
        print(
            name, {k: [r["first_s"] for r in v] for k, v in trials.items()}, flush=True
        )
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    dest = catalog.with_name("cycle-replay-" + checksum(payload)[:16] + ".json")
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(payload)
    ensure(dest.read_bytes() == payload, "artifact changed")
    print(dest)


if __name__ == "__main__":
    replay(sys.argv[1])
