import unittest
from copy import deepcopy

from PIL import Image

from desktop_cross import validate
from desktop_cross_check import replay
from desktop_cross_view import measure
from desktop_reuse import fingerprint, request


class CrossedViews(unittest.TestCase):
    def setUp(self):
        self.spec = [
            {"goal": "a", "views": ["a", "aa"]},
            {"goal": "a", "views": ["a", "ab"]},
            {"goal": "b", "views": ["b", "ba", "c"]},
            {"goal": "b", "views": ["b", "bb", "c"]},
        ]
        self.seal = fingerprint(self.spec)
        self.data = []
        index = 0
        for n in (0, 3, 1, 2):
            turns = []
            for v in self.spec[n]["views"]:
                index += 1
                q = request(index, self.spec[n]["goal"], "CLICK" if turns else None)
                q["past"] = ["CLICK"] * len(turns)
                turns.append(
                    {
                        "view": v,
                        "history": [[j, j] for j in range(index - len(turns), index)],
                        "prompt": fingerprint(q),
                        "metrics": {"reason": "stop"},
                        "reply": "CLICK",
                    }
                )
            self.data.append(
                {
                    "case": n,
                    "seal": self.seal,
                    "binary": "demo",
                    "order": "P",
                    "turns": turns,
                }
            )

    def check(self):
        return replay(self.data, self.spec, "demo", "P", self.seal)

    def test_no_coordinates_synthesized(self):
        self.assertEqual(self.check()[2], ["CLICK"] * 3)

    def test_paired_bitmaps(self):
        a = Image.new("RGB", (9, 8))
        b = a.copy()
        b.putpixel((1, 3), (0, 2, 4))
        b.putpixel((8, 5), (6, 1, 0))
        self.assertEqual(measure(a, b), {"box": (1, 3, 9, 6), "pixels": 2, "max": 6})

    def test_equality_not_visual_perturbation(self):
        im = Image.new("RGB", (3, 4))
        with self.assertRaises(ValueError):
            measure(im, im)
        with self.assertRaises(ValueError):
            measure(im, Image.new("RGB", (4, 4)))

    def test_input_pair(self):
        for field, content in (
            ("goal", "changed"),
            ("views", ["b", "bb", "z"]),
            ("views", ["b", "ba", "c"]),
        ):
            p = deepcopy(self.spec)
            p[3][field] = content
            with self.assertRaises(ValueError):
                validate(p)

    def test_prior_reply_changed(self):
        self.data[1]["turns"][0]["reply"] = "CLICK 1 1"
        with self.assertRaises(ValueError):
            self.check()

    def test_no_partial_pairs(self):
        self.data[-1]["turns"].pop()
        with self.assertRaises(ValueError):
            self.check()

    def test_context_is_local(self):
        self.data[2]["turns"][0]["history"] = [[1, 1]]
        with self.assertRaises(ValueError):
            self.check()
