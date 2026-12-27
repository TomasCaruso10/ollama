import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from audit import audit
from camera import frame
from diagnostics import center
from incremental import incremental


class SplitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "split"
        self.events = [
            [
                0,
                "start",
                10,
                1,
                160,
                4,
                1,
                89,
                {"mode": "split96_fresh", "final_width": 96},
            ]
        ]
        for i in range(10):
            t = i / 10
            digest = hashlib.sha256(frame(i, 10, 160)).hexdigest()
            self.events.extend(
                [
                    [t, "frame", i, digest],
                    [
                        t + 0.01,
                        "rx",
                        t + 0.009,
                        {"kind": "frame", "idx": i, "sha": digest},
                    ],
                ]
            )
            if i == 3:
                self.events.append([0.31, "submit", 1, [1, 2, 3], 0])
            if i == 7:
                self.bind = {
                    "kind": "bind",
                    "id": 1,
                    "idx": 7,
                    "floor": 6,
                    "sha": hashlib.sha256(frame(7, 10, 96)).hexdigest(),
                    "prefix": {"tokens": 80},
                    "wait": 0.01,
                }
                self.events.append([0.72, "rx", 0.715, self.bind])
        self.events.extend(
            [
                [
                    0.93,
                    "rx",
                    0.925,
                    {
                        "kind": "done",
                        "id": 1,
                        "text": "right",
                        "cached": 80,
                        "eval_us": 207000,
                    },
                ],
                [0.935, "publish", 1, 0, 9],
                [1, "rx", 1, {"kind": "finished"}],
                [1, "end", 10, 1],
            ]
        )

    def score(self):
        self.path.write_text("".join(json.dumps(e) + "\n" for e in self.events))
        return audit(self.path)

    def test_cycle_is_not_age(self):
        result = self.score()
        self.assertEqual(result["age"], [235, 235])
        self.assertEqual(result["lat"], [625, 625])
        self.assertEqual(result["current_all"], [1, 1])
        self.assertEqual(result["full_prefix"], 1)
        self.assertEqual(result["selected"], 4)

    def test_two_observations(self):
        self.events[0][5] = 2
        for event in self.events:
            if event[1] == "submit":
                event[3] = [3]
        result = self.score()
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["selected"], 2)
        self.assertEqual(result["age"], [235, 235])

    def test_missed_prefix_still_scored(self):
        self.bind["prefix"]["tokens"] = 81
        result = self.score()
        self.assertEqual(result["full_prefix"], 0)
        self.assertEqual(result["current_all"], [1, 1])

    def test_not_fresh(self):
        self.bind["floor"] = 7
        with self.assertRaises(AssertionError):
            self.score()

    def test_bad_tail(self):
        self.bind["sha"] = hashlib.sha256(frame(7, 10, 160)).hexdigest()
        with self.assertRaises(AssertionError):
            self.score()

    def test_premature_output(self):
        self.bind["prefix"]["token"] = 1
        with self.assertRaises(AssertionError):
            self.score()

    def test_question_bytes(self):
        images = [base64.b64encode(frame(i, 10, 160)).decode() for i in range(4)]
        for question in ["¿A dónde se dirige?", "← ou → ?", "Left or right?"]:
            a = incremental(images[:3], question, True)
            b = incremental(images, question)
            self.assertTrue(b["Prompt"].startswith(a["Prompt"]))
            self.assertEqual(b["Media"][:3], a["Media"])
            for item in b["Media"]:
                off = item["tag_offsets"][0]
                self.assertTrue(
                    b["Prompt"]
                    .encode()[off:]
                    .startswith(f"[img-{item['id']}]".encode())
                )

    def test_pixels(self):
        for i in range(120):
            self.assertLess(
                abs(center(frame(i, 10, 96)) - center(frame(i, 10, 160))), 2
            )


if __name__ == "__main__":
    unittest.main()
