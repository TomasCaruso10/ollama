"""Optional recurrence lease tested on full, chronological camera frames.

Only learn exact *ordered* visual cycles of 2..4 different states. A live
answer may remain pending while one of these states is on screen. It cannot
be dispatched until the original view returns within the ordinary camera
tolerance. No ignored regions, UI labels, expected actions or model feedback.
"""

from collections import deque

from desktop_scene import Scene, delta, pixels


class Cycle(Scene):
    size = 4
    expiry = 2.30

    def __init__(self, *, detail=False):
        super().__init__(detail=detail)
        self.ready = True
        self.continuation = None
        self.last_idx = 0
        self.last_time = None
        self.log = deque(maxlen=self.size * 2 + 1)
        self.due = None
        self.route = ()
        self.last_checked = None
        self.observed = 0
        self.holds = 0
        self.returns = 0

    def start(self, idx, sha, jpeg):
        if idx < self.last_idx:
            raise ValueError("frame reversal")
        if self.continuation != (idx, sha):
            self.log.clear()
            self.log.append((sha, None))
            self.last_time = None
        super().start(idx, sha, jpeg)
        self.last_idx = idx
        self.continuation = None
        self.last_checked = None
        self.ready = True
        self.route = ()
        self.due = None

    def learn(self, now):
        seq = list(self.log)
        for count in range(2, self.size + 1):
            if len(seq) < count * 2 + 1:
                break
            past = seq[-(count * 2 + 1) :]
            # Require two full observed periods and the current phase.
            labels = [sha for sha, _ in past]
            pattern = labels[:count]
            if len(set(pattern)) != count or labels != pattern * 2 + [pattern[0]]:
                continue
            first = past[count][1] - past[0][1]
            second = past[-1][1] - past[count][1]
            maximum = max(first, second)
            if (
                maximum > self.expiry
                or now - past[-1][1] > maximum
                or abs(first - second) > max(0.25, maximum * 0.45)
            ):
                continue
            return tuple(pattern[1:]), now + min(self.expiry, maximum * 1.25 + 0.10)
        return (), None

    def change(self, idx, sha, jpeg, now):
        if self.origin is None:
            return None
        if idx <= self.last_idx or self.last_time is not None and now < self.last_time:
            raise ValueError("out of order cycle frames")
        frame, reference, before = self.origin
        self.last_idx, self.last_time = idx, now
        self.observed += 1
        if self.log[0][1] is None:
            self.log[0] = (reference, now)
        threshold = max(24, round(before.width * before.height * 0.00015))
        fine = {}
        if sha == reference:
            changed = 0
        elif self.last_checked and self.last_checked[0] == sha:
            changed = self.last_checked[1]
        else:
            after = pixels(jpeg)
            changed = delta(before, after)
            if self.detail and changed < threshold:
                from desktop_detail import evidence

                fine = evidence(before, after, changed, threshold)
            self.last_checked = (sha, changed)
        if changed < threshold and not fine:
            if self.due is not None:
                # No inference is recycled across a missed cycle.
                if now > self.due or self.route or sha != reference:
                    self.log.clear()
                else:
                    self.returns += 1
                self.log.append((reference, now))
            self.ready = True
            self.route, self.due = (), None
            return None
        if fine:
            # A tiny but strong edit cannot be learned as another phase.
            # A restart with the same frame retains only the new origin.
            self.log.clear()
            self.route, self.due = (), None
        elif self.ready:
            self.route, self.due = self.learn(now)
        new = not self.log or self.log[-1][0] != sha
        if (
            self.due is not None
            and now < self.due
            and (not new or self.route and sha == self.route[0])
        ):
            if new:
                self.route = self.route[1:]
                self.log.append((sha, now))
            if self.ready:
                self.holds += 1
            self.ready = False
            return None
        if self.due is not None:
            self.log.clear()
        if not self.log or self.log[-1][0] != sha:
            self.log.append((sha, now))
        self.ready = False
        self.origin = None
        self.continuation = (idx, sha)
        self.blocked_until = now + 0.18
        return {
            "origin": frame,
            "new": idx,
            "changed": changed,
            "threshold": threshold,
            **fine,
        }
