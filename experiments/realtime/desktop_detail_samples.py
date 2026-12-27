"""Calibration: character replacements and idle editor, no model, no input events.

Each JPEG comes directly from the full 800x600 guest framebuffer.
"""

import hashlib
import io
import json
import sys
import time
from itertools import combinations
from pathlib import Path

from desktop_audit import ensure
from desktop_lab import guest
from desktop_scene import delta, pixels

BASE = "4286"


def create(dest):
    dest = Path(dest)
    dest.mkdir(mode=0o700)
    samples = {}

    def snap(screen):
        data = io.BytesIO()
        screen.image().save(data, "JPEG", quality=91)
        key = hashlib.sha256(data.getvalue()).hexdigest()
        path = dest / (key + ".jpg")
        if not path.exists():
            with path.open("xb") as out:
                out.write(data.getvalue())
        return key

    for pos in range(4):
        for digit in range(0, 10, 2):
            values = [BASE[:pos] + str(digit + j) + BASE[pos + 1 :] for j in (0, 1)]
            with guest(
                dest / f"guest{pos}{digit}",
                "text",
                {"note.txt": ""},
                reference=tuple(t + "\n" for t in values),
            ) as screen:
                for page, val in enumerate(values):
                    screen.show_reference(page)
                    time.sleep(0.22)
                    quiet = []
                    for _ in range(8):
                        quiet.append(snap(screen))
                        time.sleep(0.1)
                    samples[str(pos) + val[pos]] = {"text": val, "quiet": quiet}
            print("rendered", pos, digit, flush=True)
    with (dest / "samples.json").open("x") as out:
        json.dump(samples, out, sort_keys=True, indent=2)


def probes(dest):
    path = Path(dest)
    samples = json.loads((path / "samples.json").read_bytes())
    ensure(len(samples) == 40, "missing samples")
    cache = {}

    def read(key):
        if key not in cache:
            data = (path / (key + ".jpg")).read_bytes()
            ensure(hashlib.sha256(data).hexdigest() == key, "bad fingerprint")
            cache[key] = pixels(data)
        return cache[key]

    for pos in range(4):
        for v in range(10):
            entry = samples[str(pos) + str(v)]
            ensure(
                entry["text"] == BASE[:pos] + str(v) + BASE[pos + 1 :]
                and len(entry["quiet"]) == 8,
                "bad case",
            )
            start = read(entry["quiet"][0])
            for h in entry["quiet"][1:]:
                yield pos, v, v, start, read(h)
        for a, b in combinations(range(10), 2):
            x, y = [read(samples[str(pos) + str(i)]["quiet"][0]) for i in (a, b)]
            yield pos, a, b, x, y


def measure(path):
    r = [(p, a, b, delta(x, y)) for p, a, b, x, y in probes(path)]
    for state in (False, True):
        counts = sorted(n for _, a, b, n in r if (a != b) == state)
        print(
            "change" if state else "still",
            len(counts),
            [counts[i] for i in (0, len(counts) // 2, -1)],
            "crossing 72/144",
            sum(n >= 72 for n in counts),
            sum(n >= 144 for n in counts),
        )
    print("small", sorted((n, a, b, p) for p, a, b, n in r if a != b)[:8])


if __name__ == "__main__":
    {"create": create, "measure": measure}[sys.argv[1]](sys.argv[2])
