"""Bounded phase matching without changing the image sent to the model.

An exact phase sequence may fragment into dozens of hashes due to a caret
fading in and out. Only combine differences confined to a single thin mark
or to the existing low-contrast noise floor. Never move a representative:
a chain of individually tiny edits must not walk an old label off its origin.
"""

from PIL import ImageChops

from desktop_cycle import Cycle
from desktop_scene import pixels


def narrow(a, b):
    if a.size != b.size:
        raise ValueError("screen size changed")
    r, g, b = ImageChops.difference(a, b).split()
    # Same 42-level noise floor as the standard admission monitor. At most
    # 22 different pixels, fewer than its smallest threshold of 24.
    mask = ImageChops.lighter(ImageChops.lighter(r, g), b).point([0] * 42 + [255] * 214)
    box = mask.getbbox()
    if not box:
        return True
    x, y, u, v = box
    return (
        min(u - x, v - y) <= 2
        and max(u - x, v - y) <= 22
        and mask.histogram()[255] <= 22
    )


class StripeCycle(Cycle):
    def __init__(self):
        super().__init__(detail=True)
        self.anchors = {}
        self.keys = {}
        self.restart = None
        self.last_raw = None
        self.origin_raw = None
        self.merged = 0

    def start(self, idx, sha, jpeg):
        if (
            self.restart
            and self.restart[:2] == (idx, sha)
            and self.restart[2] in self.anchors
        ):
            name = self.restart[2]
        else:
            name = sha
            self.anchors.clear()
            self.keys.clear()
            self.continuation = None
        super().start(idx, name, jpeg)
        self.anchors.setdefault(name, self.origin[2])
        self.origin_raw = sha
        self.last_raw = None
        self.restart = None

    def label(self, sha, jpeg):
        if sha == self.origin_raw:
            return self.origin[1]
        if sha in self.keys:
            name = self.keys[sha]
        elif sha in self.anchors:
            name = sha
        else:
            image = pixels(jpeg)
            name = next(
                (key for key, ref in self.anchors.items() if narrow(ref, image)), sha
            )
            if name == sha and len(self.anchors) < self.size:
                self.anchors[name] = image
            if len(self.keys) >= 32:
                self.keys.clear()
            self.keys[sha] = name
        if name == self.origin[1] and not narrow(self.origin[2], pixels(jpeg)):
            # The current query can start from a variant of the prototype.
            # Two different variants must still be compared to one another.
            return sha
        if name != sha:
            self.merged += 1
        return name

    def change(self, idx, sha, jpeg, now):
        if self.origin is None:
            return None
        key = self.label(sha, jpeg)
        if self.last_raw != sha:
            self.last_checked = None
        self.last_raw = sha
        decision = super().change(idx, key, jpeg, now)
        if decision:
            self.restart = (idx, sha, key)
        return decision
