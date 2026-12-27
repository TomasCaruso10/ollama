import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import desktop_recovery_transfer as original
from desktop_actions import parse
from desktop_dayview import fingerprint
from desktop_recovery_family_check import FRESH, fresh_grade
from desktop_recovery_second import CASES, design, documents, freeze


class SecondSet(unittest.TestCase):
    def test_stimuli_isolated(self):
        saved = original.freeze()
        new = design()
        self.assertEqual(saved, original.freeze())
        self.assertEqual(len({x[3] for p in new for x in p["tasks"]}), 10)
        self.assertEqual(
            freeze(), "1e2b510686a0dd1b679542bff8addd479dc3c44ab46866d70d9f3bc843e79665"
        )
        self.assertEqual(tuple(CASES), tuple(FRESH))
        for i, plan in enumerate(new):
            before = original.plan(i + 1)
            for a, b in zip(before["tasks"], plan["tasks"], strict=True):
                self.assertEqual(a[:2], b[:2])
                self.assertNotEqual(a[3], b[3])
                self.assertNotEqual(a[4], b[4])
        with self.assertRaisesRegex(RuntimeError, "closed"), documents():
            self.assertEqual(original.freeze(), freeze())
            raise RuntimeError("closed")
        self.assertEqual(original.freeze(), saved)

    def test_formula_and_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            work = home / "work"
            work.mkdir()
            (home / "Referencia.txt").write_text("93")
            self.assertTrue(
                all(fresh_grade(home, "job02", "A1=93", ["TYPE =31*3"]).values())
            )
            self.assertFalse(fresh_grade(home, "job02", "A1=93", ["TYPE 93"])["screen"])
            (home / "Referencia.txt").write_text("Total 59\n")
            (work / "Cofre").mkdir()
            (work / "Cofre/84-25.txt").write_text("Vale\n")
            self.assertTrue(
                all(fresh_grade(home, "job10right", "84-25=59", []).values())
            )
            (work / "Cofre/84-25.txt").write_text("Vale\n\n")
            self.assertFalse(fresh_grade(home, "job10right", "84-25=59", [])["tree"])

    def test_optional_message_profile(self):
        root = Path(__file__).resolve().parent
        baseline = root / "desktop_reflect.py"
        before = baseline.read_bytes()
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            self.assertNotEqual(
                subprocess.run(
                    ["git", "rev-parse", "--show-toplevel"],
                    cwd=d,
                    capture_output=True,
                    check=False,
                ).returncode,
                0,
            )
            target = Path(d) / "desktop_reflect.py"
            target.write_bytes(before)
            patch = (root / "desktop_recovery_briefing.patch").read_bytes()
            for flags in (["--check"], [], ["--check", "-R"]):
                subprocess.run(
                    ["git", "apply", "--no-index", *flags, "-"],
                    input=patch,
                    cwd=d,
                    check=True,
                )
            self.assertEqual(
                fingerprint(target),
                "36b3ec6e88db37cc7db9d19c157fe76f3ad54630783969f5c1b08b2053baecff",
            )
            a, b = ast.parse(before), ast.parse(target.read_bytes())
            delta = []
            for x, y in zip(ast.walk(a), ast.walk(b), strict=True):
                if (
                    isinstance(x, ast.Constant)
                    and isinstance(x.value, str)
                    and x.value != y.value
                ):
                    delta.append(x.value)
                    y.value = x.value
            self.assertEqual(len(delta), 2)
            self.assertEqual(ast.dump(a), ast.dump(b))
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    (
                        "from desktop_reflect import orient, notice; "
                        "assert 'One brief line.' in orient({'goal':'test','past':[]},'minimal')['system']; "
                        "assert 'Up, Down' in notice(['invalid',1]); "
                        "assert 'Up, Down' not in notice(['verify',1])"
                    ),
                ],
                cwd=d,
                env=os.environ | {"PYTHONPATH": str(root)},
                check=True,
            )
        self.assertEqual(baseline.read_bytes(), before)
        self.assertEqual(parse("KEY Up", (800, 600)).args, ("Up",))
        with self.assertRaises(ValueError):
            parse("KEY ArrowUp", (800, 600))
