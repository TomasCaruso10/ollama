import unittest
from unittest.mock import patch

from desktop_audit import check_changes
from desktop_flash import Flash, exposures


class Display:
    actor = None

    def __init__(self):
        self.pages = []

    def show_reference(self, page):
        self.pages.append(page)

    def image(self):
        return "image"


class Screens(unittest.TestCase):
    def test_no_foreign_or_invented_frames(self):
        inputs = {
            k: (0, {"idx": k * 10, "goal": "x", "seq": 1, "parent": k - 1})
            for k in range(1, 5)
        }
        stamp = {"steps": [{"changes": [10, 20]}], "route": "revise"}
        check_changes(3, stamp, inputs, {}, {1, 2})
        for fake in [[10], [20, 20], [40]]:
            with self.assertRaises(ValueError):
                check_changes(
                    3, dict(stamp, steps=[{"changes": fake}]), inputs, {}, {1, 2}
                )
        following = {
            "steps": [{"memory": [[3, 30]], "changes": [], "earlier": [10, 20]}]
        }
        check_changes(4, following, inputs, {3: (0, stamp)}, set())
        for widths in ([3, 1, 0], [1, 3, 0], [2, 1, 1], [3, 1]):
            grouped = dict(following["steps"][0], view_groups=widths)
            if widths == [3, 1, 0]:
                check_changes(4, {"steps": [grouped]}, inputs, {3: (0, stamp)}, set())
            else:
                with self.assertRaisesRegex(ValueError, "revision groups"):
                    check_changes(
                        4, {"steps": [grouped]}, inputs, {3: (0, stamp)}, set()
                    )
        following["steps"][0]["earlier"] = [30]
        with self.assertRaises(ValueError):
            check_changes(4, following, inputs, {3: (0, stamp)}, set())
        inputs[1][1]["seq"] = 0
        with self.assertRaises(ValueError):
            check_changes(3, stamp, inputs, {}, {1, 2})

    def test_switch_on_progress_not_output(self):
        for mode, event in [("early", "ask"), ("later", "first")]:
            with self.subTest(mode=mode):
                screen = Display()
                flash = Flash(None, screen, mode, 0.9)
                with patch("desktop_flash.time.monotonic") as clock:
                    clock.return_value = 1
                    flash.feed.read = lambda signal=event: iter(
                        [(0, signal, {"id": 7})]
                    )
                    flash.image()
                    clock.return_value = 1.6
                    flash.image()
                    clock.return_value = 2.2
                    flash.image()
                    self.assertEqual(screen.pages, [1])
                    clock.return_value = 2.6
                    flash.image()
                    flash.image()
                    self.assertEqual(screen.pages, [1, 0])
                    self.assertEqual(flash.cues["source"], [0, 7])

    def test_local_frame_not_on_wire(self):
        data = [
            (0, "frame", {"idx": 1, "captured": 0}),
            (0, "ask", {}),
            (0, "local_frame", {"idx": "L1", "captured": 0.1}),
            (0, "frame", {"idx": 2, "captured": 0.2}),
        ]
        scans, active = exposures(data, [[1, 2, 0.1], [0, 3, 0.2]])
        self.assertEqual(len(scans), 3)
        self.assertEqual([x["idx"] for x in active], ["L1", 2])
        for invalid in [[[1, -1, 0]], [[1, 4, 0]], [[1, 2, 0], [0, 1, 0]]]:
            with self.assertRaises(ValueError):
                exposures(data, invalid)
