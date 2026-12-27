import io
import random
import unittest

from PIL import Image

from desktop_cycle import Cycle
from desktop_scene import delta, pixels


def card(i):
    stream = io.BytesIO()
    Image.new(
        "RGB", (160, 120), ("white", "black", "red", "blue", "green", "cyan")[i]
    ).save(stream, "JPEG")
    return stream.getvalue()


class TestLease(unittest.TestCase):
    def setUp(self):
        self.views = [card(i) for i in range(6)]
        self.target = Cycle()
        self.token = 1
        self.now = 0
        self.target.start(1, "0", self.views[0])

    def step(self, label, step=0.2):
        self.token += 1
        self.now += step
        origin = self.target.origin
        change = self.target.change(self.token, str(label), self.views[label], self.now)
        aligned = delta(origin[2], pixels(self.views[label])) < 24
        self.assertEqual(aligned, self.target.ready)
        if change:
            self.assertEqual(change["origin"], origin[0])
            self.assertFalse(aligned)
            self.target.start(self.token, str(label), self.views[label])
        return change is not None, aligned

    def train(self, size=3):
        for _ in range(2):
            for i in range(1, size + 1):
                self.assertEqual(self.step(i % size), (True, False))
        self.assertEqual(self.step(1), (False, False))

    def test_two(self):
        self.train(2)
        self.assertEqual(self.step(0), (False, True))
        self.assertEqual(self.target.returns, 1)

    def test_third_state_never_authorizes_early(self):
        self.train(3)
        self.assertEqual(self.step(2), (False, False))
        self.assertEqual(self.step(0), (False, True))
        self.assertEqual(self.step(1), (False, False))
        self.assertEqual(self.step(2), (False, False))
        self.assertEqual(self.step(4), (True, False))

    def test_unexpected_order_and_frozen_animation(self):
        self.train(4)
        self.assertEqual(self.step(3), (True, False))
        self.setUp()
        self.train(3)
        self.assertEqual(self.step(1, 0.51), (False, False))
        self.assertEqual(self.step(1, 1.2), (True, False))

    def test_new_input_forgets_the_cycle(self):
        self.train(3)
        self.token += 1
        self.target.start(self.token, "0", self.views[0])
        self.assertEqual(self.step(1), (True, False))

    def test_no_hold_for_five(self):
        for z in range(1, 21):
            self.assertEqual(self.step(z % 5), (True, False))

    def test_unstable_and_ordering(self):
        rng = random.Random(239)
        for _ in range(720):
            self.step(rng.randrange(5), rng.choice((0.01, 0.1, 0.25, 0.32, 1.55)))
            self.assertLessEqual(len(self.target.log), 9)
        with self.assertRaises(ValueError):
            self.target.change(self.token, "0", self.views[0], self.now)
        with self.assertRaises(ValueError):
            self.target.change(self.token + 1, "0", self.views[0], self.now - 0.0001)
