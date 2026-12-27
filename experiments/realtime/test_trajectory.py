import unittest

from camera import frame, position
from diagnostics import center, visibility
from trajectory import Motion


class MotionTest(unittest.TestCase):
    def test_sampling(self):
        a = Motion(10, 1024, 12345)
        b = Motion(10, 1024, 12345)
        c = Motion(10, 1024, 98765)
        self.assertEqual(a.positions, b.positions)
        self.assertNotEqual(a.positions, c.positions)
        self.assertGreater(
            len({y - x for x, y in zip(a.turns, a.turns[1:], strict=False)}), 8
        )
        for i, x in enumerate(a.positions):
            self.assertLess(abs(center(frame(i, 10, 160, a)) - x), 1)
            if i:
                self.assertTrue(3 <= abs(x - a.x(i - 1)) <= 6)
            if i >= 2:
                self.assertEqual(
                    (x - a.x(i - 1)) * (a.x(i - 1) - a.x(i - 2)) < 0, i in a.turns
                )

    def test_original_untouched(self):
        baseline = Motion(10, 120, 0)
        for i in range(120):
            self.assertEqual(position(i, 10), position(i, 10, baseline))
            self.assertEqual(frame(i, 10, 96), frame(i, 10, 96, baseline))
        self.assertEqual(baseline.complete_turns(120), [31, 61, 91])

    def test_small_jpegs_while_stationary(self):
        for w in (48, 64):
            for i in range(29, 600, 30):
                # The center is stationary horizontally while y can move.
                a, b = (center(frame(k, 10, w)) for k in (i - 1, i))
                self.assertEqual(position(i - 1, 10), position(i, 10))
                self.assertLess(abs(a - b), 1.5)

    def test_held_display(self):
        t = [i / 10 for i in range(40)]
        rows = [{"time": 0.3, "answer": "right"}, {"time": 3.7, "answer": "left"}]
        # Moving right at 0.1..2.9 and left at 3.1..4.0.
        # Wrong from 3.1 to 3.4; then blank through 3.7.
        out = visibility(t, rows, [3.4], 10, Motion(10, 40), 4.0)
        self.assertEqual(out, {"moving_s": 3.7, "answered_s": 3.2, "correct_s": 2.9})


if __name__ == "__main__":
    unittest.main()
