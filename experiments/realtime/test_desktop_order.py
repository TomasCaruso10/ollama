import unittest
from copy import deepcopy

from desktop_order import evaluate, trace


class Shuffled(unittest.TestCase):
    def setUp(self):
        self.record = {
            "job": 0,
            "mode": 2,
            "views": ["a", "b", "c"],
            "identity": "src",
            "initial": 1,
            "closed": [1, 2, 3],
            "race": False,
            "receipt": {"1": "a", "2": "b", "3": "c"},
            "shifts": [0.31, 0.72],
            "changes": [1, 2],
            "total": 1.3,
            "text": "TYPE 22003910",
            "finish": "eos",
            "reason": "stop",
            "cached": 0,
            "tokens": 3,
            "final": 3,
        }
        self.record["trace"] = [
            [(i + 1) / 10, e, k, n, None, None]
            for i, (e, k, n) in enumerate(
                [
                    ("observed", 1, None),
                    ("accepted", 1, None),
                    ("step", 1, 0),
                    ("observed", 2, None),
                    ("discard", 1, None),
                    ("accepted", 2, None),
                    ("step", 2, 0),
                    ("observed", 3, None),
                    ("discard", 2, None),
                    ("accepted", 3, None),
                    ("step", 3, 0),
                    ("step", 3, 1),
                    ("result", 3, 2),
                ]
            )
        ]
        self.seq = (0, ["a", "b", "c"], 2)

    def result(self, record):
        r = trace(record, 0, self.seq, "src")
        return evaluate([self.seq], {"a": "2200", "b": "3910"}, [r])[2][0]

    def test_full(self):
        r = self.result(self.record)
        self.assertTrue(r["correct"])
        self.assertEqual(r["cancelled"], 2)
        self.assertTrue(
            self.result({**self.record, "text": "TYPE 39102200"})["reversed"]
        )
        self.assertFalse(
            self.result({**self.record, "finish": "length", "reason": "length"})[
                "correct"
            ]
        )

    def test_failed_fence(self):
        for k, v in [
            ("changes", [2, 1]),
            ("closed", [3]),
            ("receipt", {}),
            ("shifts", [0, 1]),
            ("identity", "other"),
        ]:
            with self.assertRaises(ValueError):
                self.result({**self.record, k: v})
        broken = deepcopy(self.record)
        broken["trace"][4], broken["trace"][5] = broken["trace"][5], broken["trace"][4]
        with self.assertRaises(ValueError):
            self.result(broken)
