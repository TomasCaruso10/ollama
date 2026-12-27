import unittest

from PIL import Image, ImageDraw

from desktop_detail import evidence, outside_stripe
from desktop_scene import delta


class SmallSignal(unittest.TestCase):
    def setUp(self):
        self.a = Image.new("RGB", (800, 600), "white")
        self.b = self.a.copy()

    def proof(self):
        return evidence(self.a, self.b, delta(self.a, self.b), 72)

    def test_both_ends(self):
        self.assertEqual(outside_stripe([4, 2, 0, 1], 7), 1)
        self.assertEqual(outside_stripe([4, 0, 2, 2], 8), 4)

    def test_lines(self):
        for box in [
            (0, 0, 1, 18),
            (0, 0, 30, 0),
            (798, 568, 799, 599),
            (780, 598, 799, 599),
        ]:
            self.b = self.a.copy()
            ImageDraw.Draw(self.b).rectangle(box, "black")
            self.assertFalse(self.proof())

    def test_small_shape(self):
        ImageDraw.Draw(self.b).rectangle((796, 596, 799, 599), "black")
        self.assertEqual(self.proof(), {"threshold": 6, "shape": [16, 8, 8]})

    def test_weak(self):
        ImageDraw.Draw(self.b).rectangle((10, 10, 16, 16), (195, 255, 255))
        self.assertGreater(delta(self.a, self.b), 0)
        self.assertFalse(self.proof())

    def test_color(self):
        ImageDraw.Draw(self.b).rectangle((0, 0, 2, 2), (255, 255, 0))
        self.assertEqual(self.proof()["shape"][0], 9)

    def test_small_and_large(self):
        draw = ImageDraw.Draw(self.b)
        draw.line((4, 4, 8, 8), "black")
        self.assertFalse(self.proof())
        draw.rectangle((0, 0, 20, 20), "black")
        self.assertFalse(self.proof())

    def test_antialias(self):
        d = ImageDraw.Draw(self.b)
        d.rectangle((1, 7, 1, 22), "black")
        d.rectangle((2, 7, 4, 22), (210, 210, 210))
        self.assertFalse(self.proof())
