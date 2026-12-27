import unittest

from PIL import Image, ImageDraw

from desktop_freshness import inspect


def trace(detail):
    return [
        (0, "goal", {"goal": "Ejemplo", "detail": detail}),
        (1, "frame", {"idx": 50, "captured": 0.999, "sha": "a"}),
        (4.3, "frame", {"idx": 51, "captured": 4.25, "sha": "b"}),
        (
            4.4,
            "result",
            {
                "id": 1,
                "sha": "a",
                "idx": 50,
                "rx": 4.15,
                "wait_frame": 50,
                "check_frame": 51,
            },
        ),
        (4.45, "execute", {"id": 1}),
        (
            4.6,
            "executed",
            {"id": 1, "physical_events": 1, "first_press": 4.5, "seq": 1},
        ),
    ]


class FreshTest(unittest.TestCase):
    def sample(self, box, detail):
        a = Image.new("RGB", (800, 600), "white")
        b = a.copy()
        ImageDraw.Draw(b).rectangle(box, fill="black")
        return inspect(trace(detail), {"a": a, "b": b}.__getitem__)[0]

    def test_same_pixels_different_criterion(self):
        box = (300, 300, 304, 303)
        self.assertEqual(self.sample(box, False)["status"], "aligned")
        self.assertEqual(self.sample(box, True)["status"], "different")

    def test_caret(self):
        out = self.sample((300, 300, 300, 319), True)
        self.assertEqual(out["status"], "aligned")
        self.assertAlmostEqual(out["screen_age"], 0.25)
        self.assertAlmostEqual(out["model_age"], 3.501)

    def test_malformed(self):
        with self.assertRaises(ValueError):
            self.sample((0, 0, 300, 319), 1)
