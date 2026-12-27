import io
import unittest

from PIL import Image, ImageDraw

from desktop_audit import check_revision
from desktop_scene import Scene, Standby, delta, pixels


def photo(box):
    img = Image.new("RGB", (800, 600), "white")
    if box:
        ImageDraw.Draw(img).rectangle(box, fill="black")
    data = io.BytesIO()
    img.save(data, format="JPEG", quality=91)
    return data.getvalue()


EMPTY = photo(None)
CARET = photo((100, 111, 101, 129))
MINI = photo((3, 5, 7, 11))
LARGE = photo((330, 4, 359, 19))


class GeometryTest(unittest.TestCase):
    def test_opt_in(self):
        normal = Scene()
        enhanced = Scene(detail=True)
        for s in (normal, enhanced):
            s.start(3, "base", EMPTY)
            self.assertIsNone(s.change(4, "caret", CARET, 1.1))
        self.assertIsNone(normal.change(5, "small", MINI, 1.2))
        got = enhanced.change(5, "small", MINI, 1.2)
        self.assertEqual(got["new"], 5)
        self.assertIn("shape", got)
        self.assertIsNone(enhanced.change(6, "large", LARGE, 2))

    def test_large_unchanged(self):
        signals = []
        for flag in (False, True):
            s = Scene(detail=flag)
            s.start(20, "first", CARET)
            signals.append(s.change(21, "large", LARGE, 0.2))
        self.assertEqual(signals[0], signals[1])
        self.assertNotIn("shape", signals[1])

    def test_after_done(self):
        for flag in (False, True):
            s = Standby(20, "base", EMPTY, detail=flag)
            for i in range(21, 27):
                self.assertIsNone(s.observe(i, "line", CARET, i / 10))
            self.assertIsNone(s.observe(27, "small", MINI, 2.7))
            self.assertIsNone(s.observe(28, "base", EMPTY, 2.8))
            for i in [29, 30]:
                self.assertIsNone(s.observe(i, "small", MINI, i / 10))
            self.assertEqual(bool(s.observe(31, "small", MINI, 3.1)), flag)

    def test_audit_fail_closed(self):
        s = Scene(detail=True)
        s.start(1, "base", EMPTY)
        report = s.change(2, "small", MINI, 0.4)
        a, b = pixels(EMPTY), pixels(MINI)
        count = delta(a, b)
        check_revision(a, b, report, True, count)
        for corrupt in [
            {"shape": [1, 2, 3]},
            {"threshold": 5},
            {"changed": count + 1},
        ]:
            self.assertRaises(
                ValueError, check_revision, a, b, report | corrupt, True, count
            )
        self.assertRaises(ValueError, check_revision, a, b, report, False, count)

    def test_pulse_unchanged(self):
        q = Standby(3, "original", EMPTY, pulse=True)
        self.assertIsNone(q.observe(4, "small", MINI, 0.4))
        r = Standby(3, "original", EMPTY, pulse=True, detail=True)
        self.assertIsNotNone(r.observe(4, "small", MINI, 0.4))
