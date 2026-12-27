import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from desktop_brief import GOAL, freeze, spec
from desktop_brief_check import LOCK, OUTCOMES, PLAN, request, results
from desktop_dayview import fingerprint


class BriefTest(unittest.TestCase):
    def test_frozen(self):
        self.assertEqual(freeze(), LOCK)
        self.assertEqual(fingerprint(Path(__file__).with_name("ENCARGO.md")), PLAN)
        for series, cases in OUTCOMES.items():
            for side, (folder, result) in cases.items():
                design = spec(series)
                self.assertIn(folder, design["fixtures"][side])
                for text in (folder, result, "guia"):
                    self.assertNotIn(text, GOAL)
                self.assertNotIn(result, design["fixtures"][side])

    def test_request(self):
        trace = [
            (0, "input", {"kind": "commit", "text": GOAL}),
            (1, "frame", {"sha": "a", "idx": 4}),
            (2, "frame", {"sha": "b", "idx": 5}),
            (2.1, "ask", {"seq": 1, "goal": GOAL, "focus": "pointer", "idx": 4}),
        ]
        self.assertEqual(request(trace), "a")
        for case in (
            trace + [trace[0]],
            trace + [trace[1]],
            trace[:1] + trace[2:],
            trace[:-1],
        ):
            with self.assertRaises(ValueError):
                request(case)

    def test_independent(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            work = home / "work"
            work.mkdir()
            (work / "guia.txt").write_text("Original\n")
            (work / "Pino").mkdir()
            note = home / "Referencia.txt"
            note.write_text("85\n")

            def read(value="85"):
                return results(home, "playa", "right", value)

            self.assertTrue(all(read().values()))
            self.assertFalse(read("_")["calculated"])
            note.write_text("85 EUR")
            self.assertFalse(read()["saved"])
            self.assertTrue(read()["made"])
            note.write_text("85")
            (work / "guia.txt").write_text("Sobrescrito")
            self.assertFalse(read()["protected"])
            (work / "Pino" / "extra").touch()
            self.assertFalse(read()["made"])
            (work / "Otro").touch()
            self.assertFalse(read()["clean"])
