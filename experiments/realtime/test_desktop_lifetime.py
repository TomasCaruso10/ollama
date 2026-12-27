"""Regression: closing a guest app must not terminate its camera."""

import os
import tempfile
import time
import unittest
from pathlib import Path

from desktop_actions import parse, perform
from desktop_lab import guest


@unittest.skipUnless(
    os.environ.get("JARVIS_NESTED_DISPLAY") == "1", "requires isolated X11"
)
class Lifetime(unittest.TestCase):
    def test_last_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp) / "close"
            with guest(
                case,
                "text",
                {"note.txt": "final\n"},
                reference=("Otra\n", "Anterior\n"),
            ) as cam:
                before = cam.image()
                # One real pointer event from a prior interrupted trace. This
                # is neither a task solver nor available to any model.
                self.assertTrue(perform(cam.actor, parse("CLICK 772 26", before.size)))
                end = time.monotonic() + 3
                while time.monotonic() < end and cam.target.id in {
                    w.id for w in cam.root.query_tree().children
                }:
                    time.sleep(0.1)
                self.assertNotIn(
                    cam.target.id, {w.id for w in cam.root.query_tree().children}
                )
                time.sleep(0.4)
                self.assertNotEqual(before.tobytes(), cam.image().tobytes())
            self.assertTrue((case / "final.png").is_file())
            self.assertEqual("final\n", (case / "home/work/note.txt").read_text())
