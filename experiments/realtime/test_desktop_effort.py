import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from desktop_dayview import fingerprint
from desktop_effort_check import LOCK, PLAN, inputs_ok, select, state
from desktop_effort_run import CASES, DEVELOPMENT, STIMULI, freeze


class TestEffort(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)

    def test_stimuli(self):
        self.assertEqual({s: freeze(s) for s in STIMULI}, LOCK)
        self.assertEqual(PLAN, fingerprint(Path(__file__).with_name("ESFUERZO.md")))
        for spec in STIMULI.values():
            self.assertEqual(tuple(spec), CASES)
            self.assertEqual(len(spec["revise"]), 4)

    def test_replacement(self):
        spec = STIMULI["sierra"]["revise"]
        rows = [
            (1, "input", {"kind": "commit", "text": spec[2]}),
            (2, "ask", {"seq": 1, "id": 8, "goal": spec[2]}),
            (3, "first", {"id": 8}),
            (4, "revision", {"id": 8, "reason": "text"}),
            (5, "input", {"kind": "commit", "text": spec[3]}),
            (6, "ask", {"seq": 2, "id": 9, "goal": spec[3]}),
        ]
        inputs_ok(rows, spec)
        with self.assertRaises(ValueError):
            inputs_ok(rows + [(7, "execute", {"id": 8})], spec)
        with self.assertRaises(ValueError):
            inputs_ok(rows[:2] + rows[3:], spec)
        with self.assertRaises(ValueError):
            inputs_ok(rows + [rows[0]], spec)

    def test_rename(self):
        root = self.dir
        (root / "lago.txt").write_text("6\n")
        p = root / "sol.txt.txt"
        p.write_text("5\n")
        r = {"side": "mora.txt"}
        self.assertFalse(state(root, "base", "rename", r))
        p.rename(root / "sol.txt")
        self.assertTrue(state(root, "base", "rename", r))
        self.assertFalse(state(root, "base", "rename", {"side": "lago.txt"}))
        (root / "sol.txt").write_text("6\n")
        self.assertFalse(state(root, "base", "rename", r))

    def test_link(self):
        (self.dir / "Nieve").symlink_to(self.dir)
        self.assertFalse(state(self.dir, "base", "folder", {}))

    def test_folder(self):
        (self.dir / "Cedro").mkdir()
        self.assertFalse(state(self.dir, "sierra", "folder", {}))
        (self.dir / "papel.txt").write_text("Nota\n")
        self.assertTrue(state(self.dir, "sierra", "folder", {}))

    def test_reading(self):
        r = {"cell": "B2", "value": "73", "confirmed": True}
        self.assertTrue(state(self.dir, "bosque", "formula", r))
        for change in (
            {"confirmed": False},
            {"cell": "A1"},
            {"value": "_"},
            {"value": "=59+14"},
        ):
            self.assertFalse(state(self.dir, "bosque", "formula", r | change))

    def test_selection(self):
        d = {
            k: {"mode": v, "series": "base", "score": 4, "penalized": 100}
            for k, v in DEVELOPMENT.items()
        }
        d["B"]["score"] = 6
        d["D"]["score"] = 3
        d["D"]["penalized"] = 3
        self.assertEqual(select(d), DEVELOPMENT["A"])
        d["C"]["penalized"] = 90
        self.assertEqual(select(d), DEVELOPMENT["C"])
        d["D"]["series"] = "sierra"
        with self.assertRaises(ValueError):
            select(d)
