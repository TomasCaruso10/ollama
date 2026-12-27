"""Optional actuator-side continuity check on the isolated RGB display.

Not an authorization boundary: two different destinations can look identical,
and a change is possible between capture and delivery. The actor sees pixels
only. It may yield an interrupted prefix but never redirects or retries keys.
"""

from time import monotonic

from PIL import Image

from desktop_input import Permit
from desktop_scene import delta


def view(image):
    if image.mode != "RGB" or image.width * 3 != image.height * 4:
        raise ValueError("expected a lab RGB display")
    return image.resize((200, 150), Image.Resampling.BOX)


LIMIT = 1500  # 5% of 200 x 150, each changed by >=42 levels on at least one channel


class TypingPermit(Permit):
    def __init__(self, channel, seq, connected, reference, capture, length):
        super().__init__(channel, seq, connected)
        self.reference = view(reference)
        self.capture = capture
        self.length = length
        self.inspected = -1
        self.peak = 0
        self.tripped = None
        self.cost = 0.0

    def __call__(self):
        if self.tripped is not None or not super().__call__():
            return False
        # perform() also checks between modifiers and at exit. Don't charge
        # those as new letters. emit() still checks the text generation
        # atomically for *each* physical press, including after capture.
        if self.characters == self.inspected or self.characters >= self.length:
            return True
        start = monotonic()
        count = delta(self.reference, view(self.capture()))
        end = monotonic()
        self.inspected = self.characters
        self.cost += end - start
        self.peak = max(self.peak, count)
        if count >= LIMIT:
            self.tripped = end
            return False
        return super().__call__()

    def measurements(self, start):
        return {
            **super().measurements(start),
            "typing_watch": {
                "samples": self.inspected + 1,
                "changed_peak": self.peak,
                "cost": self.cost,
                "trip": self.tripped - start if self.tripped is not None else None,
            },
        }

    def emit(self, fn):
        return self.tripped is None and super().emit(fn)


def verify_trace(p, length, complete, logged):
    report = p["typing_watch"]
    trip = report["trip"]
    peak, samples = report["changed_peak"], report["samples"]
    sent = p["characters_sent"]
    if (
        type(sent) is not int
        or type(samples) is not int
        or type(peak) is not int
        or not 0 <= peak <= 30000
        or not 0 <= sent <= samples <= length
        or samples > sent + 1
        or not 0 <= report["cost"] <= logged
        or complete
        and sent != length
        or (peak >= LIMIT) != (trip is not None)
        or trip is not None
        and (
            complete
            or samples != sent + 1
            or not (p["last_press"] or 0) <= trip <= logged
        )
    ):
        raise ValueError("inconsistent typing watch")
