import tempfile
import unittest
from pathlib import Path

from desktop_recovery_transfer import CASES, PAIRS, freeze, plan
from desktop_recovery_transfer_check import EXPECT, grade, inputs


class Transfer(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.note = self.home / "Referencia.txt"
        self.root = self.home / "work"
        self.root.mkdir()

    def test_cases(self):
        self.assertEqual(
            freeze(), "ad42cb2277de785147822f761ee18e506fc87484a5f570bda8df7d067f9c4e76"
        )
        self.assertEqual(set(EXPECT), set(CASES))
        self.assertEqual(len(CASES), 10)
        self.assertEqual(len({case[2] for case in CASES.values()}), 10)
        self.assertEqual([k for p in PAIRS for k in p], list(CASES))
        for i in (0, 6, -1, False):
            with self.assertRaises(ValueError):
                plan(i)

    def test_formula(self):
        self.note.write_text("92\n")
        self.assertFalse(grade(self.home, "job02", "A1=92", ["TYPE 92"])["screen"])
        self.assertTrue(
            all(grade(self.home, "job02", "A1=92", ["TYPE =23*4"]).values())
        )
        self.assertTrue(all(grade(self.home, "job02", "A1=92;=23*4", []).values()))
        self.assertFalse(grade(self.home, "job02", "_", ["TYPE =23*4"])["screen"])
        self.note.write_text("=23*4\n")
        self.assertFalse(grade(self.home, "job02", "A1=92;=23*4", [])["note"])

    def test_move_is_not_copy(self):
        self.note.write_text(CASES["job04"][3])
        (self.root / "Norte").mkdir()
        (self.root / "Norte/sol.txt").write_text("Sol\n")
        (self.root / "luz.txt").write_text("Luz\n")
        self.assertTrue(all(grade(self.home, "job04", "-", []).values()))
        (self.root / "sol.txt").write_text("Sol\n")
        self.assertFalse(grade(self.home, "job04", "-", [])["tree"])

    def test_preserve_bytes(self):
        self.note.write_text("65 + 17")
        (self.root / "82").mkdir()
        (self.root / "guia.txt").write_text("Manual\n")
        score = grade(self.home, "job08right", "65+17=82", [])
        self.assertTrue(score["tree"] and score["screen"])
        self.assertFalse(score["note"])
        (self.root / "82/spare").touch()
        self.assertFalse(grade(self.home, "job08right", "65+17=82", [])["tree"])

    def test_single_instruction(self):
        events = [
            (0, "input", {"kind": "commit", "text": "A"}),
            (1, "ask", {"goal": "A", "seq": 1, "focus": "pointer"}),
        ]
        inputs(events, "A")
        for rows in (events + events[:1], events[:-1]):
            with self.assertRaises(ValueError):
                inputs(rows, "A")
        with self.assertRaises(ValueError):
            inputs(events, "B")
