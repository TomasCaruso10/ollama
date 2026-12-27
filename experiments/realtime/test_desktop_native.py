"""Protocol and GNOME input checks without a display, microphone or network."""

import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image

from desktop_native import Desktop, LocalWire, Voice, action
from desktop_wayland import SIZE, stream


class TestNative(unittest.TestCase):
    def setUp(self):
        self.p = SimpleNamespace(
            node=7, size=(1920, 1080), notify=Mock(), stop=threading.Event()
        )
        self.w = LocalWire()
        self.d = Desktop(self.p, self.w, Mock())
        self.v = Voice(".", self.d.interrupt)
        self.image = Image.new("RGB", SIZE)

    def ask(self, n=1):
        self.v.onset(n)
        self.d.voice_event(self.v, ("final", n, "nota"))
        self.d.updates(0)
        self.d.frame(self.image)
        idx, sha, _ = self.d.active
        self.w.send("seen", idx=idx)
        return {"id": self.d.ticket, "idx": idx, "sha": sha, "reason": "stop"}

    def test_unchanged_order_after_done(self):
        self.w.send("result", **self.ask(), text="DONE")
        self.d.frame(self.image)
        self.assertIsNone(self.d.order)
        self.assertFalse(self.v.stop.is_set())
        self.ask(2)
        self.assertEqual(self.w.incoming.queue[-1]["turns"][0]["text"], "nota")
        self.p.notify.assert_not_called()

    def test_late_action(self):
        r = self.ask()
        self.v.onset(2)
        self.w.send("result", **r, text="CLICK 33 22")
        self.d.frame(self.image)
        self.assertIn("cancel", [m["event"] for m in self.w.incoming.queue])
        self.assertIsNone(self.d.order)
        self.p.notify.assert_not_called()

    def test_empty_speech(self):
        self.v.onset(1)
        self.d.voice_event(self.v, ("final", 1, ""))
        self.d.frame(self.image)
        self.assertEqual(self.d.ticket, 0)
        self.ask(2)

    def test_monitor(self):
        monitor = (7, {"source_type": 1, "size": self.p.size})
        self.assertEqual(stream({"devices": 3, "streams": [monitor]}), (7, self.p.size))
        with self.assertRaises(PermissionError):
            stream({"devices": 1, "streams": [monitor]})
        with self.assertRaises(ValueError):
            stream({"devices": 3, "streams": [monitor, monitor]})
        self.w.send("result", **self.ask(), text="CLICK 400 300")
        self.d.frame(self.image)
        event = self.p.notify.call_args_list[0].args
        self.assertEqual(event[:3], ("PointerMotionAbsolute", "udd", 7))
        self.assertAlmostEqual(event[3], 961.2)
        self.assertAlmostEqual(event[4], 540.9)

    def test_screen_changed(self):
        self.w.send("result", **self.ask(), text="KEY ENTER")
        self.d.frame(Image.new("RGB", SIZE, "white"))
        self.p.notify.assert_not_called()
        self.assertEqual(self.d.lapses, 1)

    def test_super_and_reserved(self):
        self.w.send("result", **self.ask(), text="KEY SUPER")
        self.d.frame(self.image)
        self.assertEqual(
            [c.args[2:] for c in self.p.notify.call_args_list], [(65515, 1), (65515, 0)]
        )
        with self.assertRaises(ValueError):
            action("KEY SHIFT+CTRL+F12")

    def test_release_on_onset(self):
        def sent(*args):
            if args[-1] == 0:
                self.v.onset(2)

        self.p.notify.side_effect = sent
        self.w.send("result", **self.ask(), text="TYPE abc")
        self.d.frame(self.image)
        self.assertEqual(self.p.notify.call_count, 2)
        self.assertEqual(self.d.partial[0]["sent"], "a")
        self.assertEqual(self.d.past, [])

    def test_stop_during_drag(self):
        def sent(*args):
            if args[0] == "PointerButton" and args[-1] == 1:
                self.p.stop.set()

        self.p.notify.side_effect = sent
        self.w.send("result", **self.ask(), text="DRAG 20 20 40 40")
        self.d.frame(self.image)
        self.assertEqual([c.args[-1] for c in self.p.notify.call_args_list[1:]], [1, 0])

    def test_close_waits_for_frame_and_cancel(self):
        r = self.ask()
        self.w.send("result", **r, text="DONE")
        self.w.finish(1)
        self.assertEqual(
            [m["event"] for m in self.w.incoming.queue][-2:], ["cancel", "end"]
        )
