import unittest

from desktop_reuse import order, request, terminal
from desktop_reuse_compare import pair


class ReuseTest(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(sorted(order("P")), list(range(10)))
        self.assertEqual(order("P"), list(reversed(order("Q"))))

    def test_transfer(self):
        self.assertEqual(request(5, "Task", None)["receipt"], 0)
        self.assertEqual(request(6, "Task", "bad")["past"], ["bad"])
        self.assertEqual(request(6, "Task", "bad")["receipt"], 5)

    def result(self, **kw):
        return {
            "id": 2,
            "idx": 2,
            "sha": "jpeg",
            "text": "KEY ab",
            "route": "next",
            "reason": "stop",
            "steps": [
                {
                    "step": 0,
                    "ticket": 2,
                    "finish": "eos",
                    "memory": [[1, 1]],
                    "history_ends": [23, 0],
                    "cached": 23,
                    "tokens": 56,
                    "eval_count": 90,
                    "elapsed_us": 320,
                    "eval_us": 180,
                    "prefill_us": 135,
                    **kw,
                }
            ],
        }

    def test_cold(self):
        cold = self.result(history_ends=None, memory=[])
        self.assertIsNone(terminal(cold, 2, "jpeg", None, True)["cuts"])
        self.assertIsNone(terminal(cold, 2, "jpeg", None, False)["cuts"])

    def test_warm(self):
        self.assertEqual(terminal(self.result(), 2, "jpeg", 23, True)["cuts"], [23, 0])
        self.assertEqual(
            terminal(self.result(cached=0), 2, "jpeg", 23, True)["cached"], 0
        )
        for x in (
            self.result(history_ends=None),
            self.result(memory=[]),
            self.result(history_ends=[24, 0]),
        ):
            self.assertRaises(ValueError, terminal, x, 2, "jpeg", 23, True)

    def test_mismatches(self):
        item = {
            "reason": "stop",
            "reply": "abc",
            "tokens": 100,
            "prompt": "sha",
            "view": "x",
        }
        a = [item, item]
        self.assertEqual(pair(a, a), "equal")
        self.assertEqual(pair(a, [item, item | {"reply": "zzz"}]), "different_final")
        self.assertEqual(
            pair(a, [item | {"reply": "zzz"}, item]), "different_first_or_missing"
        )
        self.assertRaises(ValueError, pair, a, [item, item | {"view": "y"}])
