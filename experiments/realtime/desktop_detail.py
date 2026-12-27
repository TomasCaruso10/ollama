"""Small two-dimensional changes on the *entire* camera frame, with no OCR.

The ordinary pixel gate always takes precedence. Only sub-threshold
differences qualify for the additional shape test. One- or two-pixel-thick
stripes (e.g. insertion carets) do not qualify on their own. No bounding box
or other hint goes to a model. This is not an identification or safety rule.
"""

from PIL import ImageChops

MINIMUM = 6
HARD = 72


def outside_stripe(axis, n):
    return n - max(
        (a + b for a, b in zip([0] + axis, axis + [0], strict=True)), default=0
    )


def evidence(before, after, count, baseline):
    if count < MINIMUM or count >= baseline:
        return {}
    bands = ImageChops.difference(before, after).split()
    if len(bands) != 3:
        raise ValueError("expected RGB")
    mask = ImageChops.lighter(ImageChops.lighter(*bands[:2]), bands[2]).point(
        [0] * HARD + [1] * (256 - HARD)
    )
    n = mask.histogram()[1]
    if n < MINIMUM or n > count:
        return {}
    # At most baseline - 1 changed pixels. Work on only rows and columns
    # containing strong pixels even for widely separated changes.
    columns, rows = mask.getprojection()
    xs = [x for x, v in enumerate(columns) if v]
    ys = [y for y, v in enumerate(rows) if v]
    if min(len(xs), len(ys)) < 2:
        return {}
    sx, sy = [0] * mask.width, [0] * mask.height
    v = mask.load()
    for y in ys:
        for x in xs:
            if v[x, y]:
                sx[x] += 1
                sy[y] += 1
    a, b = outside_stripe(sx, n), outside_stripe(sy, n)
    if min(a, b) < 2:
        return {}
    return {"threshold": MINIMUM, "shape": [int(n), int(a), int(b)]}


def compare(path):
    from collections import Counter

    from desktop_detail_samples import probes
    from desktop_scene import delta

    details = []
    for p, a, b, before, after in probes(path):
        n = delta(before, after)
        d = evidence(before, after, n, 72)
        details.append((a != b, n >= 72, bool(d) or n >= 72, n, p, a, b))
    print(Counter(row[:3] for row in details))
    print("misses", [r[3:] for r in details if r[0] and not r[2]][:12])


if __name__ == "__main__":
    import sys

    compare(sys.argv[1])
