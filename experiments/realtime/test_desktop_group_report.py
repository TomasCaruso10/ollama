import unittest

from desktop_group_report import check, compare, digest, restore


class Groups(unittest.TestCase):
    def test_same_picture_different_time(self):
        current = {"views": ["same"], "public": {"goal": "look"}}
        old = {"views": ["a", "b", "a"], "frame": 5, "reply": "WAIT", "public": {}}
        widths, sig = restore([(3, 5)], current, {3: old})
        self.assertEqual(widths, [3, 1])
        for changed in (
            {"views": ["b", "a", "a"]},
            {"reply": "DONE"},
            {"public": {"goal": "act"}},
        ):
            _, other = restore([(3, 5)], current, {3: {**old, **changed}})
            self.assertNotEqual(sig, other)
        with self.assertRaisesRegex(ValueError, "different image"):
            restore([(3, 6)], current, {3: old})

    def test_group_receipt_vs_hits(self):
        record = {
            "tokens": 9,
            "cached": 0,
            "view_groups": [1, 2, 0],
            "history_ends": [6, 0],
        }

        def accept(receipt):
            check([(7, 1)], receipt, {7: {"tokens": 6}}, True, [1, 2])

        accept(record)
        for edit in (
            {"view_groups": [2, 1, 0]},
            {"history_ends": [3, 0]},
            {"cached": 9},
            {"cached": -1},
        ):
            with self.assertRaises(ValueError):
                accept({**record, **edit})

    def test_no_repeated_pair(self):
        x = {
            "signature": digest([7]),
            "id": 1,
            "case": "a",
            "closed": True,
            "cached": 0,
            "marks": [6, 0],
            "prefill": 3.1,
            "eval": 4,
            "mac": 7.1,
            "tokens": 15,
            "output": 18,
            "reason": "stop",
            "reply_sha": "b",
        }
        y = {**x, "prefill": 1.1, "id": 2, "cached": 6}
        summary = compare([x, x], [y, {**y, "case": "b"}])
        self.assertEqual(summary["identical"], 1)
        self.assertEqual(summary["a"]["hits"], 0)
        self.assertEqual(summary["b"]["hits"], 1)
        self.assertEqual(summary["median_delta_prefill_ms"], -2000.0)
