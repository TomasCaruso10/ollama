"""Non-periodic camera control for the lab. Only Ubuntu knows this path."""

import random


class Motion:
    def __init__(self, hz, frames, seed=0):
        self.hz = hz
        self.positions = []
        self.turns = []
        self.segments = []
        if not seed:
            self.turns = list(range(3 * hz + 1, frames, 3 * hz))
            return
        if hz != 10:
            raise ValueError("variable-speed trajectory uses 100ms samples")
        rng = random.Random(seed)
        x = rng.randint(12, 40)
        # Each new leg has an independent speed and endpoint. No color or
        # vertical jump on a turn; no identical positions between samples.
        while len(self.positions) < frames:
            going_right = not self.positions or self.positions[-1] < 80
            target = rng.randint(115, 148) if going_right else rng.randint(12, 45)
            stride = rng.choice([3, 4, 5, 6])
            if not self.positions:
                self.positions.append(x)
                self.segments.append(0)
            else:
                self.turns.append(len(self.positions))
            while abs(target - x) >= stride and len(self.positions) < frames:
                x += stride if going_right else -stride
                self.positions.append(x)
                self.segments.append(len(self.turns))

    def x(self, i):
        return self.positions[i]

    def segment(self, i):
        return self.segments[i] if self.positions else i // (3 * self.hz)

    def complete_turns(self, count):
        if self.positions:
            # Only intervals ending at another turn are known to be complete.
            return [
                t
                for t, nxt in zip(self.turns, self.turns[1:], strict=False)
                if nxt < count
            ]
        return [i * 3 * self.hz + 1 for i in range(1, count // (3 * self.hz))]
