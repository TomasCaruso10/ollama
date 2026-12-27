import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

import desktop_recovery_portfolio as fresh
import desktop_recovery_second as before
import desktop_recovery_variety as practice
from desktop_dayview import fingerprint
from desktop_recovery_portfolio_check import (
    ORDER,
    PROFILES,
    TARGETS,
    TREES,
    choose,
    damage,
    grade,
    seal,
)


def put(folder, tree):
    folder.mkdir(exist_ok=True)
    for name, value in tree.items():
        dest = folder / name
        if isinstance(value, dict):
            put(dest, value)
        else:
            dest.write_bytes(value.encode())


class Portfolio(unittest.TestCase):
    def test_recover_clients(self):
        here = Path(__file__).resolve().parent
        for k, patch in (("R", "receipt"), ("S", "spanish")):
            with (
                self.subTest(profile=k),
                tempfile.TemporaryDirectory(dir="/tmp") as temp,
            ):
                p = Path(temp) / "desktop_reflect.py"
                p.write_bytes((here / p.name).read_bytes())
                subprocess.run(
                    ["git", "apply", "--no-index", "-"],
                    input=(
                        here / ("desktop_recovery_" + patch + ".patch")
                    ).read_bytes(),
                    check=True,
                    cwd=temp,
                )
                self.assertEqual(fingerprint(p), PROFILES[k][1])
                mod = runpy.run_path(str(p))
                ledger = mod["ledger"]
                history = [
                    "KEY A",
                    "TYPE MOVE 3 4",
                    "MOVE 7 8",
                    "KEY CTRL+A",
                    "DRAG 9 12 50 30",
                    "WAIT",
                    "TYPE Q",
                    "RIGHT 21 27",
                    "SCROLL 1",
                ]
                positions = [
                    None,
                    None,
                    [7, 8],
                    [7, 8],
                    [50, 30],
                    [50, 30],
                    [50, 30],
                    [21, 27],
                    [21, 27],
                ]
                size = [800, 600]
                expected = [[a, b] for a, b in zip(history, positions, strict=True)]
                self.assertEqual(ledger(history, size), expected)
                with self.assertRaises(ValueError):
                    ledger(["MOVE 810 130"], size)
                text = mod["grounded"](
                    {
                        "targets": "Una nota",
                        "goal": "Revisá la nota",
                        "past": history,
                        "size": size,
                    }
                )
                self.assertIn(json.dumps(expected, separators=(",", ":")), text)
                self.assertIn("Revisá la nota", text)
                self.assertNotIn("costa.txt", text)
                self.assertIn("DONE", mod["audit_notice"](["verify", 1]))
                self.assertEqual(
                    mod["orient"]({"past": [], "goal": "orden"}, "minimal")["field"],
                    "targets",
                )
                self.assertEqual(ledger([], size), [])

    def test_fixtures_restore_and_order(self):
        old = before.design()
        previous = practice.design()
        current = fresh.design()
        self.assertEqual([x["index"] for x in current], list(range(1, 6)))
        self.assertEqual([r[0] for s in current for r in s["tasks"]], list(TARGETS))
        self.assertTrue(
            all(
                a["tasks"] != b["tasks"] for a, b in zip(current, previous, strict=True)
            )
        )
        self.assertEqual(old, before.design())
        self.assertEqual(previous, practice.design())
        self.assertEqual(ORDER[:4], [("R", 1), ("S", 1), ("S", 2), ("R", 2)])
        self.assertEqual(len(set(ORDER)), 10)
        with self.assertRaises(ArithmeticError), fresh.fixtures():
            raise ArithmeticError
        self.assertEqual(old, before.design())

    def test_grade_requires_all_outputs(self):
        for key, (_, target, view) in TARGETS.items():
            with self.subTest(task=key), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                _, files, _, original = fresh.CASES[key]
                put(home / "work", TREES.get(key, files))
                note = home / "Referencia.txt"
                note.write_text(target + "\n" if target else original)
                actions = ["TYPE =39+27"] if key == "job02" else []
                self.assertTrue(all(grade(home, key, view, actions).values()))
                self.assertFalse(damage(home, key, True))
                self.assertFalse(grade(home, key, "_", actions)["screen"])
                if key == "job02":
                    self.assertFalse(grade(home, key, view, [])["screen"])
                    self.assertTrue(grade(home, key, "A1=66;=39+27", [])["screen"])
                note.write_text("No es el texto requerido")
                self.assertFalse(grade(home, key, view, actions)["note"])
                self.assertEqual(bool(damage(home, key, True)), target is None)
                (home / "work" / "extra").write_text("")
                self.assertFalse(grade(home, key, view, actions)["tree"])

    def test_move_extra_and_overwrite(self):
        for validation, key, other, folder in (
            (True, "job04", "junco.txt", "Salida"),
            (False, "job04", "area.txt", "Archivo"),
        ):
            with self.subTest(task=key), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                work = home / "work"
                original = fresh if validation else practice
                put(work, original.CASES[key][1])
                (home / "Referencia.txt").write_text(original.CASES[key][3])
                self.assertFalse(damage(home, key, validation))
                (work / other).write_text("oops")
                self.assertEqual(damage(home, key, validation), [other])
                (work / other).rename(work / folder / other)
                self.assertEqual(damage(home, key, validation), [other])

    def test_chooser_prefers_preservation_then_completion(self):
        rows = {
            k: {
                job: {"protected": [], "all": False, "closed": "budget"}
                for job in TARGETS
            }
            for k in PROFILES
        }
        self.assertEqual(choose(rows)[0], "L")
        rows["R"]["job01"]["all"] = True
        self.assertEqual(choose(rows)[0], "R")
        rows["S"]["job01"].update(all=True, closed="done")
        self.assertEqual(choose(rows)[0], "S")
        rows["R"]["job01"]["closed"] = "done"
        rows["R"]["job09"]["closed"] = "done"
        self.assertEqual(choose(rows)[0], "S")
        rows["S"]["job04"]["protected"] = ["area.txt"]
        self.assertEqual(choose(rows)[0], "R")
        rows["R"]["job07"]["protected"] = ["Referencia.txt"]
        self.assertEqual(choose(rows)[0], "L")
        del rows["S"]["job01"]
        with self.assertRaises(ValueError):
            choose(rows)

    def test_one_record_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "score.json"
            record = {"selection": "L"}
            self.assertEqual(seal(path, record, True), seal(path, record, False))
            with self.assertRaises(FileExistsError):
                seal(path, record, True)
            with self.assertRaises(ValueError):
                seal(path, {"selection": "R"}, False)
