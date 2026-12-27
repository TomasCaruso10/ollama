import unittest
from copy import deepcopy

from desktop_scorecard import assess, summarize


class BlindResults(unittest.TestCase):
    def test_attestation(self):
        frames = ["f1", "f2"]
        expected = {"sha": "bytes", "effort": "minimal", "query": "q"}
        turns = [
            {
                "message": answer,
                "cached": 10,
                "elapsed": 2,
                "first": 0.1,
                "frame": i + 1,
                "sha": frames[i],
                "finish": "eos",
                "eos": True,
                "tokens": 20,
                "prefill_us": 290,
                "memory": [] if i == 0 else [[1, 1]],
            }
            for i, answer in enumerate(["WAIT", "TYPE 4321"])
        ]
        row = {
            "source": "bytes",
            "effort": "minimal",
            "goal": "q",
            "turns": turns,
            "rank": 0,
            "mode": "rolling",
            "frames": frames,
        }

        def card(x):
            return summarize(x, 0, "rolling", frames, expected)

        def scored(x):
            return assess(
                {"metrics": [card(x)]}, [("rolling", frames)], {"f1": "4321"}
            )["rolling"][0]["exact"]

        self.assertTrue(scored(row))
        early = deepcopy(row)
        early["turns"] = early["turns"][:1]
        early["turns"][0]["message"] = "TYPE 4321"
        self.assertFalse(scored(early))
        for k, v in [("frame", 7), ("sha", "f1"), ("memory", [[2, 1]])]:
            wrong = deepcopy(row)
            wrong["turns"][1][k] = v
            with self.assertRaises(ValueError):
                card(wrong)
        cut = deepcopy(row)
        cut["turns"][1].update(eos=False, finish="length")
        self.assertFalse(scored(cut))
