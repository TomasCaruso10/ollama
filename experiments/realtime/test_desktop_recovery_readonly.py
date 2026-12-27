import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

from desktop_dayview import fingerprint
from desktop_recovery_readonly import VERSIONS, prompt, query, schedule, status


class Readonly(unittest.TestCase):
    def test_no_label_or_source_data(self):
        text = prompt(
            {"goal": "inspect", "past": ["TYPE AB"], "targets": "extra", "receipt": 2}
        )
        a = ("secret-case", "CHANGE", "old", "hash", text)
        b = ("new", "SAVE", "other", "view", text)
        q = query(1, a)
        self.assertEqual(q, query(1, b))
        self.assertEqual(
            json.loads(q["goal"]), {"request": "inspect", "delivered": ["TYPE AB"]}
        )
        self.assertFalse(q["past"] or q["receipt"] or q.get("targets"))
        self.assertEqual(schedule([a, b], "O"), schedule([a, b], "N")[::-1])

    def test_limits_never_accepted(self):
        self.assertEqual(status({"reason": "length", "reply": "DONE"}), "LIMIT")
        self.assertEqual(status({"reason": "stop", "reply": " DONE "}), "DONE")
        for s in ("done", "TYPE abc", "DONE NOW", None):
            self.assertEqual(status({"reason": "stop", "reply": s}), "INVALID")
        with self.assertRaises(ValueError):
            status({"reason": "cancelled"})

    def test_same_question_both_efforts(self):
        root = Path(__file__).resolve().parent
        runs = []
        for version, suffix in (("N", "audit"), ("O", "audit_direct")):
            with tempfile.TemporaryDirectory(dir="/tmp") as d:
                dst = Path(d) / "desktop_reflect.py"
                dst.write_bytes((root / dst.name).read_bytes())
                patch = (root / f"desktop_recovery_{suffix}.patch").read_bytes()
                subprocess.run(
                    ["git", "apply", "--no-index", "-"], cwd=d, input=patch, check=True
                )
                self.assertEqual(fingerprint(dst), VERSIONS[version])
                run = runpy.run_path(str(dst))["orient"](
                    {"goal": "read", "past": []}, "minimal"
                )
                self.assertEqual(run["field"], "targets")
                runs.append(run)
        self.assertEqual(runs[0]["effort"], "minimal")
        self.assertEqual(runs[1], runs[0] | {"effort": "none"})
