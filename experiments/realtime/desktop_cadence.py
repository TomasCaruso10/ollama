"""Bounded visual recurrence, independent of model and application.

The first two distinct transitions replace the question as usual. Only a
rapid recurrence A -> B -> A admits a brief hold the next time B appears.
Every decision (including DONE) still needs a fresh, aligned observation.
A third state or persistent departure revokes immediately or at the grace
deadline. No key, click, UI region, label or answer is examined here.
"""

from desktop_scene import Scene, delta, pixels


class Cadence(Scene):
    period = 1.45
    grace = 0.72

    def __init__(self):
        super().__init__()
        self.ready = True
        self.chain = None
        self.pair = None
        self.waiting = None
        self.last_change = None
        self.cached = None

    def start(self, idx, sha, jpeg):
        super().start(idx, sha, jpeg)
        self.ready = True
        self.cached = None
        self.waiting = None
        self.pair = None
        self.last_change = None
        if self.chain is not None:
            # Only native revisions reuse the very same observed frame,
            # not a new task, post-action frame, or a later retry.
            num, sig, old, at, closed = self.chain
            if num == idx and sha == sig:
                self.pair = old
                self.last_change = at
                self.ready_pair = closed
        self.chain = None

    def change(self, idx, sha, jpeg, now):
        if self.origin is None:
            return None
        frame, key, before = self.origin
        if idx <= frame:
            raise ValueError("invalid observation order")
        minimum = max(24, round(before.width * before.height * 0.00015))
        if sha == key:
            count, repeated = 0, False
        elif self.cached and self.cached[0] == sha:
            _, count, repeated = self.cached
        else:
            img = pixels(jpeg)
            count = delta(before, img)
            repeated = (
                count >= minimum
                and self.pair is not None
                and delta(self.pair, img) < minimum
            )
            self.cached = sha, count, repeated

        if count < minimum:
            if self.waiting is not None:
                if now - self.waiting <= self.grace:
                    self.last_change = now
                else:
                    self.ready_pair = False
            self.ready = True
            self.waiting = None
            return None
        known = (
            repeated
            and self.last_change is not None
            and now - self.last_change <= self.period
        )
        if known and self.ready_pair:
            if self.waiting is None:
                self.waiting = now
            if now - self.waiting < self.grace:
                self.ready = False
                return None
        self.chain = (idx, sha, before, now, known and self.waiting is None)
        self.ready = False
        self.origin = None
        self.waiting = None
        self.blocked_until = now + 0.18
        return {"origin": frame, "new": idx, "changed": count, "threshold": minimum}
