"""Offline diagnostic contract using the real native dispatcher and synthetic frames."""

import hashlib
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from desktop_native import Desktop, LocalWire, NativeSession, Voice
from desktop_observe import caption, group, render, summary
from desktop_observer import Recorder, picture, rows, sessions
from desktop_session import VisualSession
from desktop_wayland import SIZE


class TraceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "private"
        self.r = Recorder(self.root)
        self.addCleanup(self.r.close)
        self.w = LocalWire()
        self.p = SimpleNamespace(
            size=(1920, 1080), node=4, notify=Mock(), stop=threading.Event()
        )
        self.d = Desktop(self.p, self.w, Mock(), self.r)
        self.v = Voice(".", self.d.interrupt)
        self.im = Image.new("RGB", SIZE)
        self.other = Image.new("RGB", SIZE, "white")

    def ask(self):
        self.v.onset(1)
        self.d.voice_event(self.v, ("final", 1, "abrí la calculadora"))
        self.d.updates(0)
        self.d.frame(self.im)

    def result(self, text, image=None):
        idx, digest, _ = self.d.active
        self.w.send(
            "result",
            id=self.d.ticket,
            idx=idx,
            sha=digest,
            reason="stop",
            text=text,
            elapsed=1.75,
            steps=[{"tokens": 907, "eval_count": 14, "irrelevant": "excluded"}],
        )
        self.d.frame(image or self.im)

    def read(self):
        self.r.close()
        self.assertFalse(self.r.failed.is_set())
        return list(rows(self.r.folder))

    def test_exact_image_and_action(self):
        self.ask()
        _, digest, _ = self.d.active
        self.result("CLICK 400 300")
        ticket, im, _, at = self.d.after
        self.d.after = (ticket, im, 0, at)
        self.d.frame(self.other)
        events = self.read()
        by = {e["event"]: e for e in events}
        self.assertEqual(by["ask"]["image"], digest)
        self.assertEqual(
            hashlib.sha256(picture(self.r.folder, digest)).hexdigest(), digest
        )
        self.assertEqual(
            by["sent"]["events"][0], ["PointerMotionAbsolute", 961.2, 540.9]
        )
        self.assertEqual(by["sent"]["events"][-1], ["PointerButton", 272, 0])
        self.assertTrue(by["after"]["changed"])
        self.assertNotIn("excluded", str(events))
        self.assertIn("0.000977", summary(events))
        self.assertEqual(render(self.r.folder, by["ask"], "CLICK 400 300").size, SIZE)
        self.assertEqual(self.r.folder.stat().st_mode & 0o777, 0o700)
        for file in self.r.folder.iterdir():
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)

    def test_repeated_and_unchanged(self):
        self.ask()
        for i in range(3):
            self.result("KEY ENTER")
            ticket, im, _, at = self.d.after
            self.d.after = (ticket, im, 0, at)
            self.d.next_at = 0
            self.d.frame(self.im)
        events = self.read()
        self.assertIn("×3", caption(3, group(events)[3]))
        self.assertEqual(
            [r["changed"] for r in events if r["event"] == "after"], [False] * 3
        )
        self.assertEqual(len(list(self.r.folder.glob("*.jpg"))), 1)

    def test_obsolete_response(self):
        self.ask()
        self.v.onset(2)
        self.result("KEY ENTER")
        events = self.read()
        self.assertEqual([r["event"] for r in events][-2:], ["cancel", "result"])
        self.assertTrue(events[-1]["late"])
        self.p.notify.assert_not_called()

    def test_screen_discard(self):
        self.ask()
        self.result("CLICK 33 40", self.other)
        events = self.read()
        self.assertEqual(events[-1]["cause"], "screen")
        self.assertIn("image", events[-1])
        self.p.notify.assert_not_called()

    def test_partial_input(self):
        self.ask()
        self.p.notify.side_effect = lambda *a: self.v.onset(2) if a[-1] == 0 else None
        self.result("TYPE hola")
        last = self.read()[-1]
        self.assertEqual(last["event"], "interrupted")
        self.assertEqual(last["characters_sent"], 1)
        self.assertEqual(len(last["events"]), 2)

    def test_real_bridge_receipts(self):
        import base64
        import json

        from desktop_reserve import ReserveBridge

        session = NativeSession.__new__(NativeSession)
        session.provider = "terra"
        session.conn = Mock()
        session.trace = self.r
        bridge = ReserveBridge(self.w, session, None, effort="none", chronological=True)
        self.ask()
        bridge.desktop(self.w.incoming.get_nowait())
        bridge.desktop(self.w.incoming.get_nowait())
        observation, turn = [
            json.loads(c.args[0].split(b"\r\n")[1])
            for c in session.conn.send.call_args_list
        ]
        bridge.event(
            {
                "event": "observed",
                "frame": 1,
                "sha256": observation["payload"]["sha256"],
            }
        )
        bridge.event({"event": "accepted", "id": 1, "frame": 1})
        bridge.event(
            {
                "event": "result",
                "id": 1,
                "frame": 1,
                "body": {
                    "step": 0,
                    "finish": "eos",
                    "eos": True,
                    "message": "KEY SUPER",
                    "tokens": 908,
                    "eval_count": 13,
                },
            }
        )
        self.d.frame(self.im)
        records = {r["event"]: r for r in self.read()}
        self.assertEqual(turn["payload"]["kind"], "terra")
        for k in ["system", "text", "effort"]:
            self.assertEqual(records["prompt"][k], turn["payload"][k])
        self.assertEqual(
            picture(self.r.folder, records["ask"]["image"]),
            base64.b64decode(observation["payload"]["jpeg"]),
        )
        self.assertEqual(records["result"]["tokens"], 908)
        self.assertEqual(records["sent"]["action"], "KEY SUPER")
        self.assertEqual(self.p.notify.call_count, 2)

    def test_prompt_correlated(self):
        session = NativeSession.__new__(NativeSession)
        session.trace = self.r
        with patch.object(VisualSession, "send") as send:
            session.send(
                "next",
                id=5,
                frame=9,
                payload={"system": "system", "text": "test", "effort": "none"},
            )
        event = self.read()[-1]
        self.assertEqual(event["system"], send.call_args.kwargs["payload"]["system"])
        self.assertEqual(event["id"], 5)
        self.assertEqual(event["frame"], 9)

    def test_no_frames_in_silence(self):
        for _ in range(5):
            self.d.frame(self.im)
        self.assertEqual(self.read(), [])
        self.assertFalse(list(self.r.folder.glob("*.jpg")))

    def test_retention_only_known_files(self):
        self.ask()
        self.read()
        other = self.r.folder / "unrelated"
        other.write_text("keep")
        os.utime(self.r.folder, (0, 0))
        new = Recorder(self.root)
        new.close()
        self.assertEqual(sessions(self.root), [new.folder])
        self.assertEqual(list(self.r.folder.iterdir()), [other])

    def test_private_limit(self):
        self.r.limit = 200
        self.ask()
        self.result("KEY SUPER")
        self.r.close()
        self.assertTrue(self.r.failed.is_set())
        self.assertEqual(list(rows(self.r.folder))[-1]["event"], "limit")
        self.assertEqual(self.p.notify.call_count, 2)

    def test_unsafe_directory(self):
        self.r.close()
        unsafe = self.root / "unsafe"
        unsafe.mkdir()
        unsafe.chmod(0o755)
        new = Recorder(unsafe)
        new.close()
        self.assertTrue(new.failed.is_set())
        self.assertEqual(list(unsafe.iterdir()), [])


@unittest.skipUnless(os.environ.get("DISPLAY"), "GTK display required")
class WindowTest(unittest.TestCase):
    def test_follow_pause_review(self):
        import io
        import time

        from gi.repository import GLib, Gtk

        from desktop_observe import window

        def widgets(w):
            yield w
            if isinstance(w, Gtk.Container):
                for c in w.get_children():
                    yield from widgets(c)

        def tick():
            end = time.monotonic() + 0.62
            while time.monotonic() < end:
                GLib.MainContext.default().iteration(False)
                time.sleep(0.002)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            win = window(root)
            self.addCleanup(win.destroy)
            follow = next(w for w in widgets(win) if isinstance(w, Gtk.CheckButton))
            table = next(w for w in widgets(win) if isinstance(w, Gtk.TreeView))
            images = [
                w
                for w in widgets(win)
                if isinstance(w, Gtk.Image) and w.get_size_request()[0] == 480
            ]
            buf = io.BytesIO()
            Image.new("RGB", SIZE, "purple").save(buf, format="JPEG")
            r = Recorder(root)
            self.addCleanup(r.close)
            r("ask", 1, goal="test", jpeg=buf.getvalue())
            r("result", 1, text="CLICK 23 45")
            r("after", 1, jpeg=buf.getvalue(), changed=False)
            tick()
            self.assertEqual(len(images), 2)
            self.assertTrue(all(im.get_pixbuf() for im in images))
            self.assertEqual(len(table.get_model()), 2)
            follow.set_active(False)
            r("ask", 2, goal="second", jpeg=buf.getvalue())
            r.close()
            tick()
            self.assertEqual(len(table.get_model()), 2)
            follow.set_active(True)
            self.assertEqual(len(table.get_model()), 3)
            self.assertIsNone(images[1].get_pixbuf())
            table.set_cursor(1)
            self.assertIsNotNone(images[1].get_pixbuf())
