import unittest

from desktop_layouts import layout
from desktop_layouts_check import LABELS, goal_check, signature, zones


class LayoutTest(unittest.TestCase):
    def test_locked(self):
        for key in LABELS:
            plan = layout(key)
            signature(plan)
            items = plan["tasks"]
            self.assertEqual(6, len({item["tag"] for item in items}))
            for task in LABELS[key]:
                first, second = [q for q in items if q["family"] == task]
                self.assertEqual(first["reference"], second["reference"])
                self.assertEqual(first["files"], second["files"])
                self.assertEqual(first["goal"], second["goal"])
                self.assertNotEqual(first["app_side"], second["app_side"])
                self.assertNotIn(LABELS[key][task], first["goal"])
                self.assertNotIn(LABELS[key][task], first["reference"])
            items[1]["app_side"] = items[0]["app_side"] + "!"
            with self.assertRaises(ValueError):
                signature(plan)

    def test_request(self):
        rows = [(0, "input", {"text": "A"}), (0.1, "ask", {"goal": "A", "past": []})]
        goal_check(rows, "A")
        with self.assertRaises(ValueError):
            goal_check([*rows, (1, "input", {"text": "A"})], "A")
        with self.assertRaises(ValueError):
            goal_check([*rows, (1, "ask", {"goal": "B"})], "A")

    def test_coordinates(self):
        for side in ("left", "right"):
            app, editor = zones(side)
            xs = [*range(app[0], app[2]), *range(editor[0], editor[2])]
            self.assertEqual(list(range(800)), sorted(xs))
