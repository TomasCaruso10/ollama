"""Bounded, nonsemantic transport credit for a live screen.

Keep recording locally when the link stalls. The codec base only advances
when a frame is sent; never let old pointer/keyboard work resume on reconnect.
This is independent of content, application, model, or whether it was correct.
"""

import time


class Flight:
    def __init__(self, size=12, ttl=1.5):
        if size < 1 or ttl <= 0:
            raise ValueError("invalid window")
        self.size = size
        self.ttl = ttl
        self.pending = {}
        self.proof = None
        self.offline = False
        self.generation = 0
        self.cut = None

    def room(self):
        return len(self.pending) < self.size

    def sent(self, idx, digest, captured):
        if not self.room() or idx in self.pending:
            raise BufferError("out of credit")
        if self.proof is None:
            self.proof = captured
        self.pending[idx] = (digest, captured)

    def seen(self, idx, digest):
        if not self.pending or next(iter(self.pending)) != idx:
            raise ValueError("invalid acknowledgement order")
        sha, captured = self.pending[idx]
        if sha != digest:
            raise ValueError("incorrect frame")
        self.pending.pop(idx)
        self.proof = captured

    def fresh(self, now):
        return self.proof is not None and now - self.proof < self.ttl

    def transition(self, now):
        if not self.offline and self.proof is not None and not self.fresh(now):
            self.generation += 1
            self.cut = now
            self.offline = True
            return "stalled"
        if self.offline and self.fresh(now) and self.proof >= self.cut:
            self.offline = False
            return "resumed"
        return None

    def lease(self, connected, clock=time.monotonic):
        generation = self.generation

        def valid():
            return (
                connected()
                and not self.offline
                and self.generation == generation
                and self.fresh(clock())
            )

        return valid
