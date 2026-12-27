import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import holdout
from compare_windows import instruction, selection


class BlindAssessment(unittest.TestCase):
    def setUp(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(holdout, "OUT", root):
                holdout.make("data", 78, 3)
            self.data = json.loads((root / "data.input.json").read_text())
            self.labels = json.loads((root / "data.labels.json").read_text())
        self.results = []
        for case in self.data["cases"]:
            self.assertEqual(set(case), {"uid", "table"})
            self.results.append(
                {
                    "uid": case["uid"],
                    "method": "two_adj",
                    "question": "recent",
                    "prompt": instruction("recent", 4),
                    "keys": selection("two_adj", case),
                    "prefix": {"tokens": 54, "elapsed": 0.31},
                    "last": {
                        "tokens": 76,
                        "cached": 54,
                        "text": "left",
                        "token": 917,
                        "elapsed": 0.26,
                    },
                }
            )

    def score(self):
        return holdout.analyze(self.labels, self.data, self.results)["two_adj"]

    def test_mirror_and_missed_cache(self):
        self.results[0]["last"]["cached"] = 0
        s = self.score()
        self.assertEqual(s["all"], [3, 6])
        self.assertEqual(s["pairs"], [0, 3])
        self.assertEqual(s["full_prefix"], 5)
        self.assertEqual(s["ties"], 0)

    def test_reordered(self):
        self.results[1]["keys"].reverse()
        with self.assertRaises(AssertionError):
            self.score()

    def test_separation_does_not_select_by_content(self):
        for c in self.data["cases"]:
            for method, tick in [
                ("one_one", 3),
                ("one_one_400", 2),
                ("one_one_500", 1),
                ("one_one_long", 0),
            ]:
                self.assertEqual(
                    selection(method, c),
                    [c["table"][f"{tick}/160"], c["table"]["6/96"]],
                )

    def test_missing(self):
        self.results.pop()
        with self.assertRaises(AssertionError):
            self.score()

    def test_label_leak_not_scored(self):
        self.results[-1]["prompt"] += "left"
        with self.assertRaises(AssertionError):
            self.score()

    def test_image_integrity(self):
        self.data["pool"][self.results[2]["keys"][1]] = "YQ=="
        with self.assertRaises(AssertionError):
            self.score()


if __name__ == "__main__":
    unittest.main()
