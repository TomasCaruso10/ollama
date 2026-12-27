import tempfile
import unittest
from pathlib import Path

from desktop_recovery import HOLD, SIDES, design, freeze
from desktop_recovery_check import LOCK, expected, expression, grade


class Rubric(unittest.TestCase):
    def test_locked(self):
        self.assertEqual(freeze(), LOCK)
        cards = set()
        for series in HOLD:
            for side in SIDES:
                plan = design(series)
                folder, answer = expected(series, side)
                self.assertIn("Carpeta: " + folder + "\n", plan["fixtures"][side])
                eq = expression(series, side)
                self.assertRegex(eq, r"^\d\d[-+]\d\d$")
                self.assertEqual(int(eq[:2]) + int(eq[2:]), int(answer))
                self.assertNotIn(folder, plan["brief"])
                cards.add((folder, eq))
        self.assertEqual(len(cards), 10)

    def test_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            work = home / "work"
            (work / "Puma").mkdir(parents=True)
            (work / "guia.txt").write_bytes(b"Original\n")
            note = home / "Referencia.txt"

            def ok(reading="67+25=92"):
                return all(grade(home, "marea", "left", reading).values())

            self.assertFalse(ok())
            note.write_text("92\n")
            self.assertTrue(ok())
            self.assertFalse(ok("66+26=92"))
            self.assertFalse(ok("92"))
            note.write_text("92\n\n")
            self.assertFalse(ok())
            note.write_text("92")
            self.assertTrue(ok())
            (work / "Puma" / "extra").touch()
            self.assertFalse(ok())
            (work / "Puma" / "extra").rename(work / "extra")
            self.assertFalse(ok())
            (work / "extra").rename(home / "extra")
            (work / "guia.txt").write_bytes(b"")
            self.assertFalse(ok())


class AuditControls(unittest.TestCase):
    def test_no_false_final_marker(self):
        from desktop_recovery_view import checkpoint

        events = [
            (0, "reconsider", {"review": ["length", 1]}),
            (1, "reconsider", {"review": ["verify", 2]}),
        ]
        self.assertEqual(checkpoint(events)[:2], ["reconsider", 2])
        self.assertEqual(checkpoint(events[:1])[:2], ["end", 1])

    def test_closed_replay_cannot_change(self):
        from desktop_recovery_replay import check

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "closed").write_text("wrong")
            (base / "answers.jsonl").write_text("{}\n")
            with self.assertRaisesRegex(
                (RuntimeError, ValueError, AssertionError), "incomplete"
            ):
                check(base, "AB")
