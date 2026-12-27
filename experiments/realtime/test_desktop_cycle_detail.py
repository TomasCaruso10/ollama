"""Replay numerical framebuffer fixtures; no model or application inputs."""

import io
import unittest
from hashlib import sha256

from PIL import Image

from desktop_audit import check_revision
from desktop_cycle import Cycle
from desktop_scene import delta, pixels


def jpeg(rect=None):
    panel = Image.new("RGB", (800, 600), "white")
    if rect:
        panel.paste((20, 20, 20), rect)
    raw = io.BytesIO()
    panel.save(raw, "JPEG", quality=91)
    data = raw.getvalue()
    return sha256(data).hexdigest(), data


A = jpeg()
B = jpeg((80, 80, 176, 192))
C = jpeg((80, 80, 86, 86))
D = jpeg((80, 80, 81, 98))


class DetailInMotion(unittest.TestCase):
    def setUp(self):
        self.clock = 0
        self.feed = Cycle(detail=True)
        self.feed.start(0, *A)

    def arrive(self, value, *, reason=None, ready=False):
        self.clock += 1
        before = self.feed.origin[2]
        p = self.feed.change(self.clock, *value, self.clock * 0.25)
        self.assertEqual(self.feed.ready, ready)
        if not reason:
            self.assertIsNone(p)
            return
        self.assertTrue(p)
        self.assertEqual("shape" in p, reason == "fine")
        if reason == "fine":
            self.assertLess(p["changed"], 72)
            self.assertEqual(self.feed.route, ())
            self.assertIsNone(self.feed.due)
            self.assertEqual(len(self.feed.log), 1)
        after = pixels(value[1])
        check_revision(before, after, p, self.feed.detail, delta(before, after))
        self.feed.start(self.clock, *value)

    def train(self):
        for v in (B, A, B, A):
            self.arrive(v, reason="broad")
        self.arrive(B)
        self.arrive(B)

    def test_pending_edit(self):
        self.train()
        self.arrive(C, reason="fine")
        self.arrive(B, reason="broad")
        self.arrive(B, ready=True)

    def test_edit_at_original_phase(self):
        self.train()
        self.arrive(A, ready=True)
        self.assertEqual(self.feed.returns, 1)
        self.arrive(C, reason="fine")

    def test_repetitions_do_not_teach_weak_phase(self):
        for _ in range(8):
            self.arrive(C, reason="fine")
            self.arrive(A, reason="fine")
        self.assertEqual(self.feed.holds, 0)

    def test_caret_not_edit(self):
        self.arrive(D, ready=True)
        self.arrive(D, ready=True)
        self.arrive(A, ready=True)
        self.arrive(C, reason="fine")

    def test_legacy_admits_change(self):
        self.feed = Cycle()
        self.feed.start(0, *A)
        self.train()
        self.arrive(C, ready=True)
        self.arrive(C, ready=True)

    def test_unknown_phase(self):
        self.train()
        self.arrive(jpeg((80, 80, 176, 193)), reason="broad")
        self.arrive(C, reason="broad")
        self.arrive(A, reason="fine")
