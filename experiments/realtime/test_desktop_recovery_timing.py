import unittest

from desktop_recovery_timing import summary, timeline


class Timing(unittest.TestCase):
    def test_selection_and_save_not_replacement(self):
        past = ["KEY CTRL+A", "KEY CTRL+S", "TYPE 15", "KEY CTRL+S", "DONE"]
        log = [(1, "ask", {"id": 0})]
        for i, name in enumerate(past):
            log.extend(
                [
                    (2 + i, "result", {"id": i, "sha": "a", "text": name}),
                    (
                        2.8 + i,
                        "executed",
                        {"id": i, "last_press": 2.7 + i if i != 4 else None},
                    ),
                ]
            )
        row = {
            "first": {"ask": 1, "sha": "a"},
            "seen": True,
            "later": past,
            "corrected": True,
        }
        ok = timeline(log, row, "15")
        self.assertEqual(
            ok,
            {"retyped": True, "save_before_retype": True, "edit_s": 3.7, "save_s": 4.7},
        )
        bad = timeline(log, row | {"corrected": False}, "15")
        self.assertIsNone(bad["edit_s"])
        self.assertIsNone(bad["save_s"])
        self.assertIsNone(timeline(log, row | {"seen": False}, "15"))
        self.assertEqual(
            summary({"one": ok, "two": bad})["edit_s"], {"n": 1, "median": 3.7}
        )
        with self.assertRaises(ValueError):
            timeline(log, row | {"later": past[:-1]}, "15")
