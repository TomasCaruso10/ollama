import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

from desktop_dayview import fingerprint
from desktop_recovery_last_check import (
    CHANGES,
    CLIENTS,
    ORDER,
    TARGETS,
    choose,
    final_grade,
    held,
    known,
)
from test_desktop_recovery_portfolio import put


class LastInput(unittest.TestCase):
    def test_same_client_plus_one_fact(self):
        here = Path(__file__).resolve().parent
        data = {
            "past": [
                "MOVE 90 45",
                "TYPE KEY CTRL+S",
                "MOVE 455 90",
                "KEY Return",
                "TYPE a_b",
                "WAIT",
                "KEY CTRL+A",
            ],
            "goal": "Pedido",
            "targets": "Datos",
            "size": [800, 600],
        }
        texts = {}
        for name, variant in (("R", "receipt"), ("T", "recency"), ("U", "compact")):
            with self.subTest(client=name), tempfile.TemporaryDirectory() as directory:
                f = Path(directory) / "desktop_reflect.py"
                f.write_bytes((here / f.name).read_bytes())
                subprocess.run(
                    ["git", "apply", "--no-index", "-"],
                    input=(
                        here / ("desktop_recovery_" + variant + ".patch")
                    ).read_bytes(),
                    cwd=directory,
                    check=True,
                )
                self.assertEqual(fingerprint(f), CLIENTS[name][1])
                m = runpy.run_path(str(f))
                texts[name] = m["grounded"](data)
                self.assertIn("Pedido", texts[name])
                if name == "R":
                    continue
                describe = m["recency"]
                self.assertEqual(describe([], data["size"]), "No input has been sent.")
                self.assertEqual(
                    describe(["TYPE KEY CTRL+S"], data["size"]),
                    'Last input: "TYPE KEY CTRL+S". Events after the most recent TYPE: [].',
                )
                self.assertEqual(
                    describe(["KEY Return"], data["size"]), 'Last input: "KEY Return".'
                )
                note = describe(data["past"], data["size"])
                self.assertIn('["WAIT","KEY CTRL+A"]', note)
                self.assertIn(note, texts[name])
                self.assertNotIn("CTRL+S", note)
                self.assertEqual(
                    describe(["TYPE hello", "MOVE 34 60", "KEY Ctrl+S"], data["size"]),
                    'Last input: "KEY Ctrl+S". Events after the most recent TYPE: ["MOVE 34 60","KEY Ctrl+S"].',
                )
                self.assertEqual(
                    m["orient"]({"past": [], "goal": "Pedido"}, "minimal")["effort"],
                    "none",
                )
        self.assertEqual(texts["T"].replace(note + "\n", ""), texts["R"])
        self.assertIn(json.dumps(data["past"], separators=(",", ":")), texts["U"])

    def test_new_problems_are_distinct_and_restored(self):
        original = known.design()
        fresh = held.design()
        self.assertEqual(known.design(), original)
        self.assertEqual(list(TARGETS), [r[0] for p in fresh for r in p["tasks"]])
        for x, y in zip(original, fresh, strict=True):
            for p, q in zip(x["tasks"], y["tasks"], strict=True):
                self.assertEqual(p[:2], q[:2])
                self.assertNotEqual(p[3], q[3])
                self.assertNotEqual(p[2:3] + p[4:], q[2:3] + q[4:])
        with self.assertRaises(ArithmeticError), held.documents():
            raise ArithmeticError
        self.assertEqual(known.design(), original)
        self.assertEqual(ORDER[:4], [("T", 1), ("U", 1), ("U", 2), ("T", 2)])

    def test_exact_file_and_formula_proof(self):
        for k, (_, written, reading) in TARGETS.items():
            with self.subTest(key=k), tempfile.TemporaryDirectory() as temp:
                home = Path(temp)
                _, tree, _, initial = held.CASES[k]
                put(home / "work", CHANGES.get(k, tree))
                note = home / "Referencia.txt"
                note.write_text(written or initial)
                vals, damaged = final_grade(home, k, reading, ["TYPE =13*8"])
                self.assertTrue(all(vals.values()))
                self.assertEqual(damaged, [])
                self.assertFalse(final_grade(home, k, "_", [])[0]["screen"])
                if k == "job02":
                    self.assertFalse(final_grade(home, k, reading, [])[0]["screen"])
                    self.assertTrue(
                        final_grade(home, k, reading + ";=13*8", [])[0]["screen"]
                    )
                note.write_text("extra")
                result, changed = final_grade(home, k, reading, [])
                self.assertFalse(result["note"])
                self.assertEqual(bool(changed), written is None)
                (home / "work" / "more").write_text("extra")
                self.assertFalse(final_grade(home, k, reading, [])[0]["tree"])
                if k == "job10right":
                    (home / "work/Giros/94-32.txt").write_text("changed")
                    self.assertIn(
                        "Giros/94-32.txt", final_grade(home, k, reading, [])[1]
                    )

    def test_choice_penalizes_a_false_finish_without_overlooking_damage(self):
        rows = {
            m: {k: {"all": True, "closed": "done", "protected": []} for k in TARGETS}
            for m in CLIENTS
        }
        self.assertEqual(choose(rows)[0], "R")
        rows["R"]["job01"].update(all=False)
        rows["U"]["job01"].update(all=False, closed="unfinished")
        rows["T"]["job03left"]["protected"].append("other")
        self.assertEqual(choose(rows)[0], "U")
        rows["R"]["job01"]["closed"] = "unfinished"
        self.assertEqual(choose(rows)[0], "R")
        rows["R"]["job02"]["closed"] = "budget"
        self.assertEqual(choose(rows)[0], "U")
        del rows["R"]["job04"]
        with self.assertRaises(ValueError):
            choose(rows)
