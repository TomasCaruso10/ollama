import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from desktop_recall import plan, reference_pixels


class TestRecall(unittest.TestCase):
    def store(self, root, im):
        f = io.BytesIO()
        im.save(f, "JPEG", quality=85)
        bits = f.getvalue()
        k = hashlib.sha256(bits).hexdigest()
        (root / (k + ".jpg")).write_bytes(bits)
        return k

    def test_distinguish_reference_from_full_jpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            im = Image.new("RGB", (800, 600), "white")
            a = self.store(root, im)
            im.paste("black", (223, 70, 225, 85))
            b = self.store(root, im)
            im.paste("blue", (12, 60, 100, 80))
            c = self.store(root, im)
            self.assertNotEqual(a, b)
            self.assertEqual(reference_pixels(root, a), reference_pixels(root, b))
            self.assertNotEqual(reference_pixels(root, a), reference_pixels(root, c))
            (root / (c + ".jpg")).write_bytes(b"tampered")
            with self.assertRaises((AssertionError, ValueError)):
                reference_pixels(root, c)

    def test_unique_values(self):
        self.assertEqual(len(set(plan(204, 12))), 12)
        with self.assertRaises(ValueError):
            plan(204, 0)
        with self.assertRaises(ValueError):
            plan(204, 13)
        self.assertEqual(plan(204, 6), plan("204", 6))
        self.assertNotEqual(plan(205, 6), plan("204", 6))
