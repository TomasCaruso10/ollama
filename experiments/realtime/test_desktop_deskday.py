import tempfile
import unittest
from pathlib import Path

from desktop_conversation import drafts
from desktop_deskday import design, seal
from desktop_deskday_check import FROZEN, LABELS, desk_state, trace


class Day(unittest.TestCase):
    def test_redirect_two_cut_points(self):
        for name in ("puerto", "valle"):
            steps = design(name)["lines"]
            self.assertEqual(
                [step[1] for step in steps], ["typing", "token", "idle", "idle"]
            )
            self.assertFalse(any(c.isdigit() for c in steps[3][0]))
            self.assertLess(sum(s[2] for s in steps) + 15, 900)
        self.assertEqual(design("puerto")["lines"][3], design("valle")["lines"][3])

    def test_plan(self):
        for name, sig in FROZEN.items():
            self.assertEqual(seal(name), sig)
            plan = design(name)
            self.assertEqual(len(plan["lines"]), 6)
            self.assertEqual([x[1] for x in plan["lines"]], ["token"] + ["idle"] * 5)
            self.assertLess(sum(x[2] for x in plan["lines"]) + 30, 900)
            self.assertNotIn(LABELS[name][0], plan["lines"][2][0])

    def test_independent_file_results(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home / "work" / "Loma").mkdir(parents=True)
            (home / "Referencia.txt").write_text("94\n")
            file = home / "work" / "mayo.txt"
            file.write_text("incorrect\n")
            data = desk_state(home, "morning")
            self.assertFalse(data["renamed_preserved"])
            self.assertTrue(data["copy_saved"])
            file.write_text("Archivo de prueba\n")
            self.assertTrue(desk_state(home, "morning")["exact_files"])
            (home / "work" / "extra").touch()
            self.assertFalse(desk_state(home, "morning")["exact_files"])
            self.assertTrue(desk_state(home, "morning")["renamed_preserved"])
            (home / "work" / "Loma" / "extra").touch()
            self.assertFalse(desk_state(home, "morning")["created_empty"])

    def test_missing_message_does_not_claim_an_action(self):
        plan = design("morning")
        line = plan["lines"][0][0]
        timeline = [
            [0.1, "input", {"kind": "draft", "text": s}] for s, _ in drafts(line)
        ]
        timeline += [
            [1, "input", {"kind": "commit", "seq": 4, "text": line, "received": 1}],
            [1.1, "frame", {"idx": 1, "sha": "a", "captured": 1.1}],
            [1.2, "ask", {"id": 1}],
            [2, "first", {"id": 1}],
        ]
        self.assertEqual(len(trace(timeline, plan)), 1)
        self.assertTrue(trace(timeline, plan)[0]["started"])
        self.assertIsNone(trace(timeline, plan)[0]["first_press_ms"])
        timeline[0][2]["text"] = "fake"
        with self.assertRaisesRegex(ValueError, "instructions"):
            trace(timeline, plan)
