import copy
import unittest

from desktop_hold import design, validate


class AuditTest(unittest.TestCase):
    def setUp(self):
        self.case = ("match", "a", "b")
        self.row = {
            "mode": "match",
            "first": "a",
            "other": "b",
            "trial": 0,
            "submit": 1.4,
            "total": 1.8,
            "token_steps": 2,
            "frames": ["a"] * 19,
            "trace": [
                [0.01, "accepted", 1, 1],
                [0.93, "working", 1, 1],
                [1.4, "commit", 1, 15],
                [1.42, "committed", 1, 15],
                [1.42, "step", 1, 1],
                [1.8, "result", 1, 1],
            ],
        }

    def test_pairs(self):
        plan = design({"pairs": [("a", "b"), ("a", "a"), ("b", "a")]})
        self.assertEqual(12, len(plan))
        self.assertEqual(len(set(plan)), len(plan))

    def test_wrong_output(self):
        self.assertAlmostEqual(0.4, validate(self.row, 0, self.case))
        for key, idx, value in [
            ("trace", 4, [1.39, "step", 1, 1]),
            ("trace", 5, [1.8, "result", 3, 1]),
            ("trace", 4, [1.42, "step", 1, 2]),
            ("frames", 3, "b"),
            ("trace", 3, [1.42, "accepted", 1, 15]),
        ]:
            row = copy.deepcopy(self.row)
            row[key][idx] = value
            with self.assertRaises(ValueError):
                validate(row, 0, self.case)

    def test_missing_inputs(self):
        for key, value in (("frames", []), ("frames", ["a"] * 14), ("token_steps", 3)):
            with self.assertRaises(ValueError):
                validate(dict(self.row, **{key: value}), 0, self.case)
