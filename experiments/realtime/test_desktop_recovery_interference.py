import unittest
from copy import deepcopy

from desktop_recovery_interference import assess, pairinfo, perturb, schedule


def episode():
    data = []
    for i, text in enumerate(("TYPE abc", "TYPE 2+3", "TYPE 5"), 1):
        data.extend(
            [
                (i, "result", {"id": i, "text": text}),
                (i, "execute", {"id": i, "op": "TYPE"}),
                (i, "executed", {"id": i}),
            ]
        )
    data.extend(
        [
            (4, "frame", {"idx": 18, "sha": "first"}),
            (4, "ask", {"id": 4, "receipt": 3, "past": ["TYPE 5"], "idx": 18}),
            (5, "result", {"id": 4, "sha": "first", "text": "KEY Ctrl+A"}),
            (5, "execute", {"id": 4, "op": "KEY"}),
            (5, "executed", {"id": 4}),
        ]
    )
    return data, {"after": 3, "key": "0", "event_time": 3, "elapsed": 0.1}


class Disturbance(unittest.TestCase):
    def test_order_and_pairs(self):
        plan = schedule()
        self.assertEqual(len({t for t, _, _ in plan}), 10)
        self.assertEqual([p for t, _, p in plan], list("FJJFFJJFFJ"))
        self.assertEqual([s for _, s, _ in plan[::2]], [s for _, s, _ in plan[1::2]])

    def test_observed_is_not_repaired(self):
        data, marker = episode()
        seen = perturb(data, marker)
        self.assertEqual(seen["first"], {"ask": 1, "sha": "first"})
        self.assertEqual(
            assess("5", seen, "50", True), {"seen": True, "corrected": False}
        )
        data.extend(
            [
                (6, "result", {"id": 5, "text": "TYPE 5"}),
                (6, "execute", {"id": 5, "op": "TYPE"}),
                (6, "executed", {"id": 5}),
            ]
        )
        seen = perturb(data, marker)
        self.assertFalse(assess("5", seen, "50", False)["corrected"])
        self.assertFalse(assess("5", seen, "5", True)["seen"])
        self.assertFalse(assess("5", seen, "_", True)["seen"])
        self.assertTrue(assess("5", seen, "50", True)["corrected"])
        self.assertFalse(assess("4", seen, "40", True)["corrected"])

    def test_no_disturbance_or_no_view(self):
        data, marker = episode()
        for row in (perturb(data[:6], None), perturb(data[:9], marker)):
            self.assertFalse(assess("5", row, "-", True)["seen"])
            with self.assertRaises(ValueError):
                assess("5", row, "50", True)
        self.assertTrue(perturb(data[:9], marker)["inserted"])
        self.assertFalse(perturb(data[:6], None)["inserted"])

    def test_only_matching_record(self):
        data, marker = episode()
        for m in (
            None,
            marker | {"key": "5"},
            marker | {"after": 1},
            marker | {"event_time": 1},
        ):
            with self.assertRaises(ValueError):
                perturb(data, m)
        for i, patch in (
            (10, {"past": ["TYPE 50"]}),
            (10, {"receipt": 4}),
            (11, {"sha": "wrong"}),
        ):
            rows = deepcopy(data)
            rows[i][2].update(patch)
            with self.assertRaises(ValueError):
                perturb(rows, marker)
        with self.assertRaises(ValueError):
            perturb(data[:6], marker)

    def test_same_prefix_does_not_prove_same_vision(self):
        a = {
            "start": "1",
            "first": {"sha": "a"},
            "steps": ["A", "B"],
            "seen": True,
            "all": True,
        }
        b = a | {"first": {"sha": "b"}, "steps": ["A", "C"], "all": False}
        r = pairinfo(a, b)
        self.assertFalse(r["same_post"])
        self.assertTrue(r["both_seen"])
        self.assertFalse(r["same_outcome"])
        self.assertEqual(r["common"], 1)
        self.assertFalse(
            pairinfo(a | {"first": None}, b | {"first": None})["same_post"]
        )
