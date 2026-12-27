import unittest

from PIL import Image

from desktop_region import choose_region, make_request


class RegionTest(unittest.TestCase):
    def test_unchanged(self):
        image = Image.new("RGB", (800, 600))
        self.assertIsNone(choose_region(image, image, (160, 112)))

    def test_change_anywhere(self):
        src = Image.new("RGB", (800, 600))
        for x, y in [(0, 0), (0, 599), (799, 0), (799, 599), (241, 410)]:
            dst = src.copy()
            dst.putpixel((x, y), (255, 0, 0))
            a, b, c, d = choose_region(src, dst, (160, 112))
            self.assertTrue(0 <= a <= x < c <= 800 and 0 <= b <= y < d <= 600)
            self.assertEqual((c - a, d - b), (160, 112))
        dst.putpixel((799, 0), (0, 0, 255))
        dst.putpixel((0, 599), (0, 255, 0))
        self.assertEqual(choose_region(src, dst, (160, 112)), (0, 0, 800, 600))

    def test_offset(self):
        pre, full = make_request(
            "old", "new", [581, 117, 741, 229], "Pantalla [img-1] escribí"
        )
        self.assertTrue(full["Prompt"].startswith(pre["Prompt"]))
        for i, media in enumerate(full["Media"]):
            raw = full["Prompt"].encode()[media["tag_offsets"][0] :]
            self.assertTrue(raw.startswith(f"[img-{i}]".encode()))
        self.assertEqual(full["Media"][1]["data"], "new")
        self.assertIn("x=581, y=117, width=160, height=112", full["Prompt"])
        self.assertTrue(pre["prepare_only"])
        self.assertFalse(full["prepare_only"])
