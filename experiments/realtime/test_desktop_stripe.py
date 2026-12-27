import hashlib
import io
import unittest

from PIL import Image

from desktop_audit import check_revision
from desktop_detail import evidence
from desktop_scene import delta, pixels
from desktop_stripe import StripeCycle, narrow


def picture(page, brightness=255, *, x=60, patch=False):
    im = Image.new("RGB", (320, 240), "white")
    if page:
        im.paste((0, 0, 0), (20, 30 + page * 28, 48, 50 + page * 28))
    fill = (brightness,) * 3
    im.paste(fill, (x, 100, x + 1, 118))
    if patch:
        im.paste((0, 0, 0), (101, 32, 105, 36))
    buffer = io.BytesIO()
    im.save(buffer, "JPEG", quality=93)
    raw = buffer.getvalue()
    return hashlib.sha256(raw).hexdigest(), raw


class TestStripe(unittest.TestCase):
    def setUp(self):
        self.observer = StripeCycle()
        self.idx = 1
        self.a = picture(0)
        self.observer.start(self.idx, *self.a)

    def visit(self, item):
        self.idx += 1
        monitor = self.observer
        before = monitor.origin[2]
        result = monitor.change(self.idx, *item, self.idx * 0.14)
        image = pixels(item[1])
        count = delta(before, image)
        if result:
            check_revision(before, image, result, True, count)
            self.assertFalse(monitor.ready)
            monitor.start(self.idx, *item)
        elif monitor.ready:
            self.assertLess(count, 24)
            self.assertFalse(evidence(before, image, count, 24))
        return result

    def train(self):
        for n in range(4):
            self.assertTrue(self.visit(picture(1 - n % 2, n * 40)))
        self.assertIsNone(self.visit(picture(1, 219)))
        self.assertFalse(self.observer.ready)

    def test_return(self):
        self.train()
        self.assertIsNone(self.visit(picture(1, 120)))
        self.assertFalse(self.observer.ready)
        self.assertIsNone(self.visit(picture(0, 150)))
        self.assertTrue(self.observer.ready)
        self.assertEqual(self.observer.returns, 1)

    def test_unseen(self):
        self.train()
        self.assertTrue(self.visit(picture(2, 132)))

    def test_real_detail(self):
        self.train()
        self.assertIsNone(self.visit(self.a))
        self.assertIn("shape", self.visit(picture(0, 120, patch=True)))
        self.assertEqual(len(self.observer.log), 1)

    def test_broad_with_blink(self):
        self.train()
        self.assertIsNone(self.visit(self.a))
        edit = self.visit(picture(0, 255, patch=True))
        self.assertGreaterEqual(edit["changed"], 24)
        self.assertNotIn("shape", edit)

    def test_deadline(self):
        self.train()
        self.idx += 24
        self.assertTrue(self.visit(picture(1, 13)))

    def test_no_drift(self):
        # Both differ from the empty anchor by a thin line, but their
        # differences from one another are not confined to a single mark.
        self.visit(picture(1))
        self.visit(picture(0, 0, x=62))
        self.assertTrue(self.visit(picture(0, 0, x=87)))

    def test_cap(self):
        for i in range(110):
            self.visit(picture(i % 5, i % 250, x=41 + i % 7))
            self.assertLessEqual(len(self.observer.anchors), 4)
            self.assertLessEqual(len(self.observer.keys), 32)

    def test_markup(self):
        a = Image.new("RGB", (60, 60), "white")
        for box, expected in [
            ((3, 3, 4, 25), True),
            ((3, 3, 5, 14), True),
            ((3, 3, 5, 15), False),
            ((3, 3, 4, 26), False),
            ((3, 3, 6, 6), False),
        ]:
            b = a.copy()
            b.paste((0, 0, 0), box)
            self.assertEqual(narrow(a, b), expected)
        self.assertRaises(ValueError, narrow, a, a.resize((30, 30)))

    def test_independent_start(self):
        self.train()
        self.idx += 1
        self.observer.start(self.idx, *self.a)
        self.assertEqual(len(self.observer.anchors), 1)
        self.assertTrue(self.visit(picture(1, 10)))
