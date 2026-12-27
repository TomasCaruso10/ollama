import unittest

from desktop_headroom import LOCK, facts, freeze, prefix


def result(n=884, finish="eos", text="BAD", ack=384):
    return [
        [1, "ask", {"idx": 2}],
        [
            2,
            "result",
            {
                "id": 3,
                "steps": [
                    {"step": 0, "finish": finish, "headroom": ack, "eval_count": n}
                ],
                "text": text,
                "reason": "length" if finish == "length" else "stop",
            },
        ],
    ]


class Margin(unittest.TestCase):
    def test_locked(self):
        self.assertEqual(freeze(), LOCK)

    def test_truncation(self):
        a, _ = facts(result(), 384)
        b, _ = facts(result(896, "length", None), 384)
        self.assertEqual((a["added_tokens"], b["added_tokens"]), (372, 384))
        self.assertEqual((a["added_complete"], b["added_complete"]), (1, 0))
        self.assertEqual(facts(result(512), 384)[0]["over"], 0)

    def test_legacy(self):
        row = result(512, "length", None, 0)
        del row[-1][-1]["steps"][0]["headroom"]
        self.assertEqual(facts(row, 0)[0]["turns"], 1)
        self.assertRaises(ValueError, facts, row, 384)
        self.assertRaises(ValueError, facts, result(), 0)

    def test_receipts(self):
        for row in (
            result(897),
            result(512, "length", "BAD"),
            result(64, ack=96),
            result(9, "eos", None),
            result() + result(),
        ):
            self.assertRaises(ValueError, facts, row, 384)

    def test_prefix(self):
        self.assertEqual(prefix(["VIEW", "TYPE"], ["VIEW", "CLICK", "TYPE"]), 1)
        self.assertEqual(prefix(["VIEW"], ["VIEW", "CLICK"]), 1)
        self.assertEqual(prefix([], ["VIEW"]), 0)
