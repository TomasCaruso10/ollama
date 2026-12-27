import unittest

from desktop_deskday import seal
from desktop_redirect_check import SCHEDULE, receipts


def example():
    return [
        (0, "ask", {"id": 1, "seq": 4}),
        (1, "execute", {"id": 1, "op": "TYPE", "args": ["Titulo"]}),
        (1.5, "input", {"seq": 5, "received": 1.5}),
        (
            1.51,
            "interrupted",
            {"id": 1, "seq": 4, "characters_sent": 3, "last_press": 1.49},
        ),
        (2, "ask", {"id": 2, "seq": 8, "partial": [{"sent": "Tit"}]}),
        (3, "first", {"id": 2}),
        (3.01, "input", {"seq": 9, "received": 3.01}),
        (3.02, "revision", {"id": 2, "reason": "text"}),
        (3.03, "cancel_ack", {"id": 2}),
        (4, "ask", {"id": 3, "seq": 12, "partial": [{"sent": "Tit"}]}),
        (5, "ask", {"id": 4, "seq": 16, "partial": [{"sent": "Tit"}]}),
    ]


class Redirect(unittest.TestCase):
    def test_design(self):
        for name, _, signature, _, _ in SCHEDULE.values():
            self.assertEqual(signature, seal(name))

    def test_dual(self):
        t = receipts(example())
        self.assertEqual(t["prefix"], "Tit")
        self.assertTrue(t["token_cut"] and t["typing_cut"] and t["partial_sent"])
        self.assertEqual(t["late_presses"], 0)
        self.assertEqual(t["margin_ms"], 10)

    def test_after_cut(self):
        samples = example()
        samples[3][2]["last_press"] = 1.6
        self.assertEqual(receipts(samples)["late_presses"], 1)
        samples[5] = (3.04, "first", {"id": 2})
        self.assertFalse(receipts(samples)["token_cut"])

    def test_history_stale(self):
        samples = example()
        samples[-1][2]["partial"] = [{"sent": "Titulo"}]
        self.assertFalse(receipts(samples)["partial_sent"])
        self.assertFalse(receipts(samples[:-1])["partial_sent"])

    def test_no_ack(self):
        self.assertFalse(
            receipts([x for x in example() if x[1] != "cancel_ack"])["token_cut"]
        )

    def test_wrong_action(self):
        extra = (2.5, "execute", {"id": 2, "op": "CLICK", "args": [350, 200]})
        receipt = receipts(example() + [extra])
        self.assertEqual(receipt["cancelled_executed"], 1)
        self.assertEqual(receipt["in_between"], 1)
