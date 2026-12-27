import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

from desktop_dayview import fingerprint
from desktop_recovery_caution import K, protected, trace
from desktop_recovery_selection import SOURCES


class Caution(unittest.TestCase):
    def test_client_patch_isolated(self):
        here = Path(__file__).resolve().parent
        src = here / "desktop_reflect.py"
        self.assertEqual(fingerprint(src), SOURCES["F"])
        profiles = []
        for patch, expected in (("immediate", SOURCES["H"]), ("caution", K)):
            with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
                target = Path(tmp) / src.name
                target.write_bytes(src.read_bytes())
                subprocess.run(
                    ["git", "apply", "--no-index", "-"],
                    cwd=tmp,
                    check=True,
                    input=(here / f"desktop_recovery_{patch}.patch").read_bytes(),
                )
                self.assertEqual(fingerprint(target), expected)
                profiles.append(runpy.run_path(str(target)))
        h, k = profiles
        for f in ("grounded", "orient", "position", "pointer", "repetition", "notice"):
            self.assertEqual(h[f].__code__.co_consts, k[f].__code__.co_consts)
            self.assertEqual(h[f].__code__.co_code, k[f].__code__.co_code)
        for kind in ("length", "verify", "invalid"):
            for count in range(1, 5):
                result = [p["audit_notice"]([kind, count]) for p in profiles]
                self.assertEqual(result[0] == result[1], kind == "invalid")
        for profile in profiles:
            review = profile["Review"]()
            size = [800, 600]
            self.assertEqual(
                review.inspect({"reason": "stop", "text": "DONE"}, size), ["verify", 1]
            )
            for i in (2, 3, 4):
                self.assertEqual(
                    review.inspect({"reason": "length"}, size), ["length", i]
                )
            self.assertIsNone(review.inspect({"reason": "length"}, size))
            self.assertIsNone(review.inspect({"reason": "stop", "text": "DONE"}, size))
        self.assertEqual(fingerprint(src), SOURCES["F"])

    def test_changed_other_file_not_confused_with_missing_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "work"
            (d / "Sur").mkdir(parents=True)
            for name, text in (("rio", "Agua"), ("mar", "Sal")):
                (d / (name + ".txt")).write_text(text + "\n")
            (root / "Referencia.txt").write_text("Archivo: rio.txt\nDestino: Sur\n")
            self.assertEqual(protected(root, "job04"), [])
            (d / "rio.txt").rename(d / "Sur/rio.txt")
            self.assertEqual(protected(root, "job04"), [])
            (d / "mar.txt").rename(d / "Sur/mar.txt")
            self.assertEqual(protected(root, "job04"), ["mar.txt"])
            (d / "mar.txt").write_text("Agua\n")
            self.assertEqual(protected(root, "job04"), ["mar.txt"])

    def test_exclude_output_under_different_prompts(self):
        events = [
            (0, "ask", {"id": 2}),
            (1, "result", {"id": 2, "reason": "stop", "text": "DONE", "sha": "A"}),
            (2, "ask", {"id": 3, "review": ["verify", 1]}),
            (3, "result", {"id": 3, "reason": "stop", "text": "DONE", "sha": "B"}),
            (4, "executed", {"id": 3, "physical_events": 0}),
        ]
        first, seq, check, after = trace(events)
        self.assertEqual((first, check, after), ("verify", True, []))
        events[3][2]["text"] = "KEY CTRL+S"
        events[4][2]["physical_events"] = 4
        self.assertEqual(trace(events), ("verify", seq, True, ["KEY CTRL+S"]))
        events[3][2]["sha"] = "C"
        self.assertNotEqual(trace(events)[1], seq)
        self.assertFalse(trace(events[:2])[2])
