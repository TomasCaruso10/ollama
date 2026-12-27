import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

import desktop_recovery_second as second
from desktop_dayview import fingerprint
from desktop_recovery_variety import CASES, design, fixtures, freeze
from desktop_recovery_variety_check import (
    DESIGN,
    PROFILES,
    TARGETS,
    TREES,
    choose,
    grade,
)


def fill(path, items):
    for name, data in items.items():
        if isinstance(data, dict):
            (path / name).mkdir()
            fill(path / name, data)
        else:
            (path / name).write_text(data)


class Variety(unittest.TestCase):
    def test_design_restores_existing_runner(self):
        initial = second.freeze()
        old = second.lab.freeze()
        self.assertEqual(freeze(), DESIGN)
        self.assertNotIn(DESIGN, (initial, old))
        self.assertEqual(
            [k[0] for pair in design() for k in pair["tasks"]], list(TARGETS)
        )
        with self.assertRaises(ValueError), fixtures(), second.documents():
            raise ValueError("episode stopped")
        self.assertEqual((second.freeze(), second.lab.freeze()), (initial, old))

    def test_unknown_side_effect_beats_total(self):
        data = {
            k: {job: {"protected": [], "all": False, "done": False} for job in CASES}
            for k in PROFILES
        }
        self.assertEqual(choose(data)[0], "H")
        data["K"]["job02"]["all"] = True
        data["L"]["job02"].update(all=True, done=True)
        self.assertEqual(choose(data)[0], "L")
        data["L"]["job04"]["protected"] = ["mar.txt"]
        self.assertEqual(choose(data)[0], "K")
        del data["K"]["job03left"]
        with self.assertRaises(ValueError):
            choose(data)

    def test_ten_full_file_and_screen_checks(self):
        for key, (_, note, view) in TARGETS.items():
            with self.subTest(key), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                work = home / "work"
                work.mkdir()
                fill(work, TREES.get(key, CASES[key][1]))
                ref = home / "Referencia.txt"
                ref.write_text(CASES[key][3] if note is None else note + "\n")
                sent = ["TYPE =16*7"] if key == "job02" else []
                self.assertTrue(all(grade(home, key, view, sent).values()))
                self.assertFalse(grade(home, key, "_", sent)["screen"])
                if key == "job02":
                    self.assertFalse(grade(home, key, view, [])["screen"])
                    self.assertTrue(grade(home, key, "A1=112;=16*7", [])["screen"])
                if key == "job04":
                    (work / "area.txt").rename(work / "Archivo/area.txt")
                    self.assertFalse(grade(home, key, view, sent)["tree"])
                ref.write_text("balsa.txt pato.txt\n")
                self.assertFalse(grade(home, key, view, sent)["note"])
                (work / "extra").touch()
                self.assertFalse(grade(home, key, view, sent)["tree"])

    def test_focus_is_a_prompt_not_a_file_reader(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            target = Path(d) / "desktop_reflect.py"
            target.write_bytes((root / target.name).read_bytes())
            subprocess.run(
                ["git", "apply", "--no-index", "-"],
                cwd=d,
                input=(root / "desktop_recovery_focus.patch").read_bytes(),
                check=True,
            )
            self.assertEqual(fingerprint(target), PROFILES["L"][1])
            profile = runpy.run_path(str(target))
            q = {"past": [], "goal": "Verify", "size": [800, 600]}
            orient = profile["orient"](q, "minimal")
            self.assertEqual(orient["effort"], "none")
            self.assertEqual(orient["text"], q["goal"])
            self.assertEqual(orient["field"], "targets")
            self.assertIn(
                "x=85, y=123",
                profile["pointer"](["MOVE 85 123", "KEY Right"], q["size"]),
            )
            self.assertNotIn("26 * 3", target.read_text())
            self.assertNotIn("faro.txt", target.read_text())
            self.assertNotIn("desktop_recovery", target.read_text())
