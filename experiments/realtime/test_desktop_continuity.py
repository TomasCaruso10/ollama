import time
import unittest

from PIL import Image

from desktop_continuity import TypingPermit, verify_trace, view
from desktop_input import TextInput


class TestTypingWatch(unittest.TestCase):
    def setUp(self):
        self.initial = Image.new("RGB", (800, 600), "#161616")
        self.channel = TextInput()
        self.seq = self.channel.submit("commit", "document").seq
        self.start = time.monotonic()

    def permit(self, capture):
        return TypingPermit(
            self.channel, self.seq, lambda: True, self.initial, capture, 2
        )

    def test_after_first_character_and_no_retry(self):
        images = iter([self.initial, Image.new("RGB", (800, 600), "white")])
        grant = self.permit(lambda: next(images))
        for _ in range(3):
            self.assertTrue(grant())
        self.assertTrue(grant.emit(lambda: None))
        grant.characters += 1
        self.assertFalse(grant())
        self.assertFalse(grant())
        self.assertFalse(grant.emit(self.fail))
        state = grant.measurements(self.start)
        now = time.monotonic() - self.start
        verify_trace(state, 2, False, now)
        for change in (
            {"changed_peak": 1499},
            {"samples": 1},
            {"trip": now + 1},
            {"trip": None},
            {"cost": -1},
        ):
            altered = {**state, "typing_watch": {**state["typing_watch"], **change}}
            with self.assertRaises(ValueError):
                verify_trace(altered, 2, False, now)
        with self.assertRaises(ValueError):
            verify_trace(state, 2, True, now)

    def test_recipient_not_inferred(self):
        for width in (0, 32, 40, 80):
            after = self.initial.copy()
            after.paste((128, 128, 128), (0, 0, width, 600))
            grant = self.permit(lambda img=after: img)
            self.assertEqual(grant(), width < 40)
            self.assertEqual(grant.peak, width // 4 * 150)

    def test_text_superseded_during_inspection(self):
        def edit():
            self.channel.submit("draft", "other window")
            return self.initial

        grant = self.permit(edit)
        self.assertFalse(grant())
        self.assertFalse(grant.emit(self.fail))
        self.assertIsNone(grant.tripped)
        verify_trace(
            grant.measurements(self.start), 2, False, time.monotonic() - self.start
        )

    def test_end_does_not_check_a_new_character(self):
        grant = self.permit(lambda: self.initial)
        for _ in range(2):
            self.assertTrue(grant())
            self.assertTrue(grant.emit(lambda: None))
            grant.characters += 1
        self.assertTrue(grant())
        state = grant.measurements(self.start)
        self.assertEqual(state["typing_watch"]["samples"], 2)
        verify_trace(state, 2, True, time.monotonic() - self.start)

    def test_does_not_weaken_atomic_revocation(self):
        grant = self.permit(lambda: self.initial)
        self.assertTrue(grant())
        self.channel.stop()
        self.assertFalse(grant.emit(self.fail))
        self.assertFalse(grant())

    def test_reject_unexpected_display(self):
        for img in (self.initial.convert("L"), Image.new("RGB", (16, 9))):
            with self.assertRaises(ValueError):
                view(img)
