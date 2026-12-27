import random
import unittest

from desktop_cadence import Cadence
from desktop_scene import delta, pixels
from test_desktop_scene import shot


class Recurrent(unittest.TestCase):
    def setUp(self):
        self.views = {
            k: shot((3, 3, 30, 30), v)
            for k, v in (("a", "green"), ("b", "red"), ("c", "black"), ("d", "blue"))
        }
        self.g = Cadence()
        self.t = self.n = 1
        self.g.start(1, "a", self.views["a"])

    def step(self, k, t=0.2):
        self.t += t
        self.n += 1
        change = self.g.change(self.n, k, self.views[k], self.t)
        if change:
            self.g.start(self.n, k, self.views[k])
        return (change is not None, self.g.ready)

    def learn(self):
        self.assertEqual((True, True), self.step("b"))
        self.assertEqual((True, True), self.step("a"))
        self.assertEqual((False, False), self.step("b"))

    def test_recurs(self):
        self.learn()
        self.assertEqual((False, False), self.step("b"))
        self.assertEqual((False, True), self.step("a"))
        for _ in range(20):
            self.assertEqual((False, False), self.step("b", 0.5))
            self.assertEqual((False, True), self.step("a", 0.5))

    def test_new_cannot_resume(self):
        self.learn()
        self.assertEqual((True, True), self.step("c"))
        self.assertEqual((True, True), self.step("b"))

    def test_stays_away(self):
        self.learn()
        self.assertEqual((False, False), self.step("b", 0.71))
        self.assertEqual((True, True), self.step("b", 0.02))

    def test_no_chain_on_new_request(self):
        self.learn()
        self.g.start(self.n + 1, "a", self.views["a"])
        self.n += 1
        self.assertEqual((True, True), self.step("b"))

    def test_delayed_repeat(self):
        self.learn()
        self.assertEqual((False, True), self.step("a", 0.52))
        self.assertEqual((True, True), self.step("b", 1.8))

    def test_sampling(self):
        rng = random.Random(92775)
        for _ in range(350):
            k = rng.choice("ababacdbbab")
            changed, ready = self.step(k, rng.random() * 0.66)
            self.assertEqual(ready, delta(self.g.origin[2], pixels(self.views[k])) < 72)
            if changed:
                self.assertEqual(self.g.origin[0], self.n)
