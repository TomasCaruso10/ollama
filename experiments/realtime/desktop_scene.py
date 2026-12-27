"""Opt-in visual revisions, independent of app and provider. No text recognition.

Compare the camera's JPEG bytes, not a hidden desktop API. The threshold is
a sampling tradeoff, not a guarantee that a stable display is safe to act on.
"""

import io

from PIL import Image, ImageChops


def pixels(jpeg):
    with Image.open(io.BytesIO(jpeg)) as src:
        if src.format != "JPEG" or max(src.size) > 2048:
            raise ValueError("unexpected frame")
        return src.convert("RGB")


def delta(img, other):
    if img.size != other.size:
        raise ValueError("screen size changed")
    channels = ImageChops.difference(img, other).split()
    maximum = ImageChops.lighter(
        ImageChops.lighter(channels[0], channels[1]), channels[2]
    )
    hist = maximum.histogram()
    return sum(hist[42:])


class Scene:
    """Retain only one full observation; reset after every completed proposal."""

    def __init__(self, *, detail=False):
        self.detail = detail
        self.origin = None
        self.blocked_until = 0

    def start(self, idx, sha, jpeg):
        image = pixels(jpeg)
        self.origin = (idx, sha, image)
        self.last = None

    def change(self, idx, sha, jpeg, now):
        if self.origin is None:
            return None
        frame, key, img = self.origin
        if sha == key or self.last == sha:
            return None
        self.last = sha
        after = pixels(jpeg)
        count = delta(img, after)
        threshold = max(24, round(img.width * img.height * 0.00015))
        signal = {}
        if self.detail and count < threshold:
            from desktop_detail import evidence

            signal = evidence(img, after, count, threshold)
        if count < threshold and not signal:
            return None
        self.origin = None
        self.blocked_until = now + 0.18
        return {
            "origin": frame,
            "new": idx,
            "changed": count,
            "threshold": threshold,
        } | signal


class Standby:
    """Wake a still-authorized, standing goal after a persistent visual change.

    Only compare public camera frames. No gaze region, object recognition,
    application identity, content parsing, or instruction rewriting. A wake
    permits a new proposal, never a physical input by itself. In the default
    mode a single flash is ignored. Pulse mode keeps the pixel requirement,
    but uses the first qualifying frame for the proposal.
    """

    def __init__(self, idx, sha, jpeg, *, pulse=False, detail=False):
        self.pulse = pulse
        self.detail = detail
        self.signal = {}
        self.idx, self.sha = idx, sha
        self.before = pixels(jpeg)
        self.threshold = max(24, round(self.before.width * self.before.height * 0.0003))
        self.last = self.idx
        self.probation = None
        self.fired = False
        self.recent = (sha, 0)

    def observe(self, idx, sha, jpeg, at):
        if self.fired or idx <= self.last:
            raise ValueError("expired or unordered observation")
        self.last = idx
        if sha != self.recent[0]:
            self.signal = {}
            changed = 0
            if sha != self.sha:
                after = pixels(jpeg)
                changed = delta(self.before, after)
                if self.detail and changed < self.threshold:
                    from desktop_detail import evidence

                    self.signal = evidence(self.before, after, changed, self.threshold)
            self.recent = (sha, changed)
        changed = self.recent[1]
        if changed < self.threshold and not self.signal:
            self.probation = None
            return
        if self.probation is None or at - self.probation[2] > 0.25:
            self.probation = (idx, at, at)
        first, start, _ = self.probation
        self.probation = (first, start, at)
        if self.pulse or (idx - first >= 2 and at - start >= 0.18):
            self.fired = True
            return {
                "origin": self.idx,
                "first": first,
                "new": idx,
                "threshold": self.threshold,
                "changed": changed,
            } | self.signal
