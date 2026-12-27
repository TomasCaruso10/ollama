import unittest

from desktop_costs import measured, summarize


class CostTest(unittest.TestCase):
    def sample(self, **kw):
        return {
            "reason": "length",
            "steps": [
                {
                    "finish": "length",
                    "cached": 0,
                    "tokens": 500,
                    "eval_count": 512,
                    "elapsed_us": 9000000,
                    "prefill_us": 3000000,
                    "eval_us": 5700000,
                    **kw,
                }
            ],
        }

    def test_length(self):
        self.assertEqual(measured(self.sample())["reason"], "length")
        with self.assertRaises(ValueError):
            measured(self.sample(finish="eos"))

    def test_counts(self):
        for bad in (
            {"tokens": -1},
            {"cached": True},
            {"cached": 501},
            {"eval_us": 10000000},
        ):
            with self.assertRaises(ValueError):
                measured(self.sample(**bad))

    def test_totals(self):
        a = measured(self.sample())
        b = measured(self.sample(cached=200))
        r = summarize([a, b])
        self.assertEqual(r["elapsed"]["total_s"], 18.0)
        self.assertEqual(r["prefill"]["p50_ms"], 3000.0)
        self.assertEqual(r["cache_hit"], 1)
        self.assertIsNone(measured({"reason": "cancelled"}))
        self.assertEqual(summarize([]), {"n": 0})
