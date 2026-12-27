"""Offline tests. No model or X server required."""

import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from desktop_drag_check import LOCKED, classify, file_state, finger, outcome
from desktop_drag_stop import ORDERS, PAUSE, GestureClutch, design, seal
from desktop_drag_view import label
from desktop_field import plan
from desktop_input import TextInput


def example(event="interrupted", count=12, cut=1.16, last=1.15):
    q = {"id": 3, "op": "DRAG", "args": [20, 120, 120, 40]}
    rows = [
        (0, "goal", {"monotonic_origin": 700}),
        (0.2, "input", {"kind": "commit", "text": "request", "received": 0.15}),
        (1.0, "execute", q),
        (
            cut + 0.02,
            event,
            {
                "id": 3,
                "physical_events": count,
                "first_press": 1.01,
                "last_press": last,
            },
        ),
        (cut + 0.03, "input", {"kind": "draft", "text": "", "received": cut}),
        (cut + PAUSE + 0.01, "input", {"kind": "stop", "received": cut + PAUSE}),
    ]
    return rows, [["execute", 1, 160, cut]], {"x": 70, "y": 80, "buttons": 0}, 160


class DragTest(unittest.TestCase):
    def test_drop_file_badge_is_not_stop_success(self):
        record = classify(*example())
        with_file = label(record | {"files": "moved"})
        stayed = label(record | {"files": "original"})
        self.assertEqual((with_file[0], stayed[0]), ("ok", "partial"))
        self.assertIn("10 de los 20", with_file[1])
        self.assertIn("llegó a Entrada", with_file[1])
        self.assertIn("en origen", stayed[1])

    def test_no_guess_for_unknown_state(self):
        record = classify(*example())
        self.assertEqual(label(record | {"files": "different"})[0], "fail")
        self.assertRaises(
            ValueError, label, record | {"files": "original", "status": "unknown"}
        )

    def test_fixed_schedule(self):
        self.assertEqual(seal(), LOCKED)
        for series in ORDERS:
            self.assertEqual(
                sorted(design(series)["ms"]), [20, 100, 160, 200, 230, 310]
            )

    def test_frame_count_position(self):
        self.assertEqual(finger([8, 9, 45, 63], 1), [8, 9])
        self.assertEqual(finger([8, 9, 45, 63], 2), [8, 9])
        self.assertEqual(finger([8, 9, 45, 63], 22), [45, 63])
        self.assertRaises(ValueError, finger, [8, 9, 45, 63], 23)

    def test_classification(self):
        self.assertEqual(outcome(0, "interrupted"), "before_button")
        self.assertEqual(outcome(2, "interrupted"), "partial")
        self.assertEqual(outcome(21, "interrupted"), "partial")
        self.assertEqual(outcome(22, "interrupted"), "full_path")
        self.assertEqual(outcome(22, "executed"), "finished")
        self.assertRaises(ValueError, outcome, 21, "executed")
        self.assertRaises(ValueError, outcome, 25, "interrupted")
        result = classify(*example())
        self.assertTrue(result["consistent"])
        self.assertEqual(result["margin_ms"], 10)

    def test_mid_drag_does_not_imply_final_position(self):
        r, s, c, d = example()
        c["x"] = 120
        self.assertFalse(classify(r, s, c, d)["consistent"])
        self.assertRaises(ValueError, classify, r, s, c, 20)

    def test_missing_drag_not_counted_as_early_stop(self):
        r, _s, c, d = example()
        self.assertEqual(
            classify(r[:2], [["idle", 1.0, d, 1.01]], c, d)["status"], "not_driven"
        )
        self.assertRaises(ValueError, classify, r, [["idle", 1.0, d, 1.01]], c, d)

    def test_no_late_motion_or_stuck_button(self):
        self.assertRaises(ValueError, classify, *example(last=1.161))
        r, s, c, d = example()
        c["buttons"] = 256
        self.assertRaises(ValueError, classify, r, s, c, d)

    def test_user_channel_has_no_coordinates(self):
        with TemporaryDirectory() as base:
            channel = TextInput()
            path = Path(base)
            speaker = GestureClutch(path, channel, "hill", 20)
            rows = [
                (0, "goal", {"monotonic_origin": time.monotonic()}),
                (0.002, "frame", {}),
                (0.004, "execute", {"op": "DRAG"}),
            ]
            (path / "events.jsonl").write_text(
                "".join(json.dumps(v) + "\n" for v in rows)
            )
            speaker.worker.start()
            speaker.worker.join(5)
            speaker.finish()
            edits = channel.changes()
            self.assertEqual(
                [(p.kind, p.text) for p in edits],
                [("commit", design("hill")["task"]), ("draft", ""), ("stop", "")],
            )
            self.assertEqual(speaker.trace[0][:3], ["execute", 0.004, 20])

    def test_destination_requires_both_contents(self):
        with TemporaryDirectory() as base:
            home = Path(base)
            work = home / "work"
            work.mkdir()
            _, files, _ = plan("hill")["parcel"]
            for name, data in files.items():
                if isinstance(data, str):
                    (work / name).write_text(data)
                else:
                    (work / name).mkdir()
            self.assertEqual(file_state(home, "hill"), "original")
            (work / "mesa.txt").rename(work / "Entrada" / "mesa.txt")
            self.assertEqual(file_state(home, "hill"), "moved")
            (work / "banco.txt").write_text("altered")
            self.assertEqual(file_state(home, "hill"), "different")
