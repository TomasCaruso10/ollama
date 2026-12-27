import io
import unittest

from PIL import Image, ImageDraw

from desktop_scene import Scene, delta, pixels
from desktop_shuffle import plan


def shot(box, color):
    image = Image.new("RGB", (800, 600), "white")
    ImageDraw.Draw(image).rectangle(box, fill=color)
    b = io.BytesIO()
    image.save(b, format="JPEG", quality=91)
    return b.getvalue()


class SceneTest(unittest.TestCase):
    def test_standby(self):
        from desktop_scene import Standby

        def raw(color):
            data = io.BytesIO()
            Image.new("RGB", (160, 120), color).save(data, "JPEG")
            return data.getvalue()

        a, b = raw("black"), raw("green")
        s = Standby(1, "a", a)
        for i, (key, bit, now) in enumerate(
            [
                ("b", b, 0.1),
                ("a", a, 0.2),
                ("b", b, 0.3),
                ("b", b, 0.4),
                ("b", b, 0.9),
                ("b", b, 1.0),
            ],
            2,
        ):
            self.assertIsNone(s.observe(i, key, bit, now))
        with self.assertRaises(ValueError):
            s.observe(6, "b", b, 1.1)
        self.assertEqual(s.observe(8, "b", b, 1.1)["first"], 6)
        with self.assertRaises(ValueError):
            s.observe(9, "b", b, 1.2)

    def test_transient_must_still_cross_pixel_threshold(self):
        from desktop_scene import Standby

        before = shot((0, 0, 50, 10), "white")
        cursor = shot((12, 50, 12, 66), "black")
        alert = shot((10, 50, 80, 70), "black")
        for pulse in (False, True):
            armed = Standby(1, "before", before, pulse=pulse)
            self.assertIsNone(armed.observe(2, "cursor", cursor, 0.1))
            first = armed.observe(3, "alert", alert, 0.2)
            if pulse:
                self.assertEqual((first["first"], first["new"]), (3, 3))
                with self.assertRaisesRegex(ValueError, "expired"):
                    armed.observe(4, "before", before, 0.3)
            else:
                self.assertIsNone(first)
                self.assertIsNone(armed.observe(4, "before", before, 0.3))

    def test_cursor(self):
        base = shot((12, 50, 13, 66), "white")
        caret = shot((12, 50, 12, 66), "black")
        scene = Scene()
        scene.start(3, "base", base)
        self.assertIsNone(scene.change(4, "caret", caret, 1.0))
        self.assertIsNone(scene.change(5, "base", base, 1.2))
        self.assertIsNone(scene.change(6, "caret", caret, 1.4))
        refreshed = shot((16, 30, 52, 49), "blue")
        data = scene.change(7, "new", refreshed, 1.5)
        self.assertEqual(data["origin"], 3)
        self.assertEqual(data["new"], 7)
        self.assertEqual(data["changed"], delta(pixels(base), pixels(refreshed)))
        self.assertGreater(scene.blocked_until, 1.6)
        self.assertIsNone(scene.change(8, "new", refreshed, 1.7))

    def test_color_change_not_grayscale(self):
        a = shot((4, 12, 98, 98), "blue")
        b = shot((4, 12, 98, 98), (0, 49, 0))
        self.assertGreater(delta(pixels(a), pixels(b)), 1000)

    def test_counterbalance(self):
        batch = plan(217, 4)
        self.assertEqual(plan("217", "4"), batch)
        self.assertEqual(sum(a == b for a, b in batch), 4)
        self.assertEqual(sum(a != b and (b, a) in batch for a, b in batch), 8)
