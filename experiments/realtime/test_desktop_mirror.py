import unittest

from PIL import Image

from desktop_brief import spec
from desktop_mirror_check import OTHER, tiles, unchanged


class Orientation(unittest.TestCase):
    def test_same_payload(self):
        for name in ("marea", "playa"):
            unchanged(name)
            a, b = spec(name), spec("espejo" + name)
            self.assertEqual(
                [a["fixtures"][i] for i in a["order"]],
                [b["fixtures"][i] for i in b["order"]],
            )
        with self.assertRaises(ValueError):
            spec("espejoprado")

    def test_preserve_edges(self):
        for s in OTHER:
            img = Image.new("RGB", (800, 600))
            calc, files = (0, 380) if s == "left" else (420, 0)
            for n, r in enumerate(
                [
                    (calc, 0, calc + 380, 600),
                    (files, 0, files + 420, 380),
                    (files, 380, files + 420, 600),
                ],
                1,
            ):
                img.paste((n, 0, 0), r)
            pieces = tiles(img, s)
            self.assertEqual(
                sum(q.width * q.height for q in pieces.values()), 800 * 600
            )
            for i, part in enumerate(pieces.values(), 1):
                self.assertEqual(part.getextrema()[0], (i, i))
