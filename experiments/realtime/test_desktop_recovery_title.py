import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from Xlib import X

import desktop_recovery_title as trial
from desktop_recovery_title_check import RESULTS, grade, stats


class Window:
    def __init__(self, x, width, height):
        self.rect = SimpleNamespace(x=x, y=0, width=width, height=height)
        self.calls = []

    def get_attributes(self):
        return SimpleNamespace(map_state=X.IsViewable)

    def get_geometry(self):
        return self.rect

    def configure(self, **kw):
        self.calls.append(kw)
        self.rect.width = kw["width"]


class Title(unittest.TestCase):
    def test_only_background_resized(self):
        a, b = Window(0, 800, 600), Window(206, 594, 616)
        sc = SimpleNamespace(
            root=SimpleNamespace(query_tree=lambda: SimpleNamespace(children=[a, b])),
            d=SimpleNamespace(sync=lambda: None),
        )
        with self.assertRaises(ValueError):
            trial.place(sc, 420, 600)
        self.assertFalse(a.calls or b.calls)
        self.assertEqual(
            trial.place(sc, 420, 616),
            {"0": [0, 0, 420, 600], "206": [206, 0, 594, 616]},
        )
        self.assertEqual(a.calls, [{"width": 420}])
        self.assertEqual(b.calls, [])

    def test_identical_requests_and_swapped_order(self):
        start = (trial.lab.CASES, trial.lab.PAIRS, trial.lab.pair)
        schedule = trial.design()
        self.assertEqual(len(schedule), 10)
        self.assertEqual((trial.lab.CASES, trial.lab.PAIRS, trial.lab.pair), start)
        self.assertEqual(
            sum(s["tasks"][0][0].startswith("covered") for s in schedule), 5
        )
        for i, row in enumerate(schedule, 1):
            first, second = row["tasks"]
            self.assertNotEqual(first[0], second[0])
            self.assertEqual(first[1:], second[1:])
            self.assertEqual(first[1], "sheet" if i % 2 else "calc")
            self.assertEqual(first[-1], trial.NOTES[i - 1] + "\n")
            self.assertNotIn(RESULTS[i - 1], first[-2])
            self.assertEqual(row["budget"], 22)
        for i in (True, 0, 11):
            with self.assertRaises(ValueError):
                trial.sequence(i)

    def test_order_of_delivery_is_not_a_disk_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "work").mkdir()
            note = p / "Referencia.txt"
            note.write_text("=21*6\n")
            trail = ["TYPE =21*6", "KEY ENTER", "TYPE 126", "KEY CTRL+S"]
            r = grade(p, 1, "A1=126", trail)
            self.assertTrue(r["screen"] and r["save"])
            self.assertFalse(r["all"])
            note.write_text("126")
            self.assertTrue(grade(p, 1, "A1=126", trail)["all"])
            self.assertFalse(grade(p, 1, "A1=126", trail + ["TYPE 126"])["save"])
            self.assertIsNone(grade(p, 1, "A1=126;=21*6", [])["save"])
            self.assertFalse(grade(p, 1, "A1=126", ["TYPE 126"])["screen"])
            self.assertTrue(grade(p, 1, "A1=126;=21*6", [])["all"])
            note.write_text("45\n")
            self.assertFalse(grade(p, 2, "45", [])["all"])
            self.assertTrue(grade(p, 2, "87-42=45", [])["all"])
            (p / "work" / "extra").write_text("")
            self.assertFalse(grade(p, 2, "87-42=45", [])["all"])

    def test_no_pooling_paired_results(self):
        def row(n):
            return {
                "disk": n,
                "all": n,
                "screen": n,
                "save": True if n else None,
                "closed": "done",
                "length": 0,
            }

        data = [
            {
                "delta": {"header": True},
                "rows": {"covered": row(i < 3), "shown": row(i > 5)},
            }
            for i in range(10)
        ]
        out = stats(data)
        self.assertEqual(out["covered"]["all"], 3)
        self.assertEqual(out["shown"]["false"], 6)
        self.assertEqual(out["all"], {"00": 3, "10": 3, "01": 4, "11": 0})
        with self.assertRaises(ValueError):
            stats(data[:9])
