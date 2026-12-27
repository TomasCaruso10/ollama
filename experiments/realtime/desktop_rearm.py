"""One optional retry after a changing frame invalidated an input preview.

The caller owns the actual reservation and retirement barrier. This object
knows only the revision number, local capture times and exact frame hashes.
It cannot send requests, authorize input, or re-use the previous result.
"""

from dataclasses import dataclass
from math import isfinite

SETTLE = 0.32
MAX_GAP = 0.28
WINDOW = 3.0


@dataclass
class Renewal:
    seq: int
    lost_at: float
    used: bool = False
    first: float | None = None
    last: float | None = None
    sha: str = ""
    samples: int = 0

    def ready(self, seq, sha, when):
        if self.used:
            return False
        if (
            seq != self.seq
            or not sha
            or not isfinite(when)
            or not 0 <= when - self.lost_at <= WINDOW
            or (self.last is not None and when <= self.last)
        ):
            self.used = True
            return False
        if self.last is None or when - self.last > MAX_GAP or self.sha != sha:
            self.first = when
            self.sha = sha
            self.samples = 0
        self.samples += 1
        self.last = when
        return self.samples >= 4 and when - self.first >= SETTLE

    def issued(self):
        self.used = True
