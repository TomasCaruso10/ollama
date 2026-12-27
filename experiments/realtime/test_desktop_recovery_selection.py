import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

from desktop_dayview import fingerprint
from desktop_recovery_interference import PROFILES
from desktop_recovery_selection import CASES, GROUPS, SOURCES, choose, metrics


def runs():
    return {
        p: {k: {"all": False, "closed": "unfinished", "seconds": 2} for k in CASES}
        for p in GROUPS
    }


class Choice(unittest.TestCase):
    def test_outcome_before_declared_finish(self):
        groups = runs()
        a, b = list(CASES)[:2]
        groups["F"][a].update(all=True, closed="done")
        groups["G"][a].update(all=True, seconds=0.01)
        groups["H"][b].update(closed="done")
        self.assertEqual(choose(groups), "F")
        groups["G"][b].update(all=True, seconds=200)
        self.assertEqual(choose(groups), "G")

    def test_common_successes_only(self):
        groups = runs()
        a, b, c = list(CASES)[:3]
        groups["F"][a].update(all=True, seconds=5)
        groups["F"][b].update(all=True, seconds=0.001)
        groups["G"][a].update(all=True, seconds=4)
        groups["G"][c].update(all=True, seconds=300)
        self.assertEqual(choose(groups), "G")
        groups["G"][a].update(seconds=5)
        self.assertEqual(choose(groups), "F")

    def test_no_omissions(self):
        groups = runs()
        self.assertEqual(choose(groups), "F")
        del groups["H"]["job09"]
        with self.assertRaises(ValueError):
            choose(groups)

    def test_failed_read_is_not_zero_latency(self):
        q = [
            (5, "ask", {"id": 1}),
            (35, "result", {"id": 1, "sha": "a", "reason": "length"}),
        ]
        self.assertIsNone(metrics(q)["reading_s"])
        with self.assertRaises(ValueError):
            metrics([*q, (36, "executed", {"id": 1})])
        q.extend(
            [
                (36, "ask", {"id": 2}),
                (46, "result", {"id": 2, "sha": "b", "reason": "stop"}),
                (46, "orientation", {"id": 2}),
            ]
        )
        self.assertEqual(metrics(q)["reading_s"], 41)
        self.assertEqual(metrics(q)["limit_read"], 1)
        self.assertFalse(metrics(q)["acted"])

    def test_direct_reading_and_loop_messages_are_isolated(self):
        base = Path(__file__).resolve().parent
        original = base / "desktop_reflect.py"
        data = original.read_bytes()
        self.assertEqual(fingerprint(original), SOURCES["F"])
        scope = {}
        for profile, variant, target in (
            ("F", None, PROFILES["F"]),
            ("G", "briefing", SOURCES["G"]),
            ("H", "immediate", SOURCES["H"]),
            ("J", "repetition", PROFILES["J"]),
        ):
            with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
                path = Path(tmp) / original.name
                path.write_bytes(data)
                if variant:
                    delta = base / ("desktop_recovery_" + variant + ".patch")
                    subprocess.run(
                        ["git", "apply", "--no-index", "-"],
                        cwd=tmp,
                        input=delta.read_bytes(),
                        check=True,
                    )
                self.assertEqual(fingerprint(path), target)
                scope[profile] = runpy.run_path(str(path))
        request = {"past": [], "goal": "read", "size": [800, 600]}
        g = scope["G"]["orient"](request, "minimal")
        h = scope["H"]["orient"](request, "minimal")
        self.assertEqual(g["effort"], "minimal")
        self.assertEqual(h, g | {"effort": "none"})
        self.assertEqual(
            scope["F"]["orient"](request, "minimal"),
            scope["J"]["orient"](request, "minimal"),
        )
        for key in ("grounded", "pointer", "audit_notice"):
            self.assertEqual(
                scope["G"][key].__code__.co_consts, scope["H"][key].__code__.co_consts
            )
        for history in ([], ["KEY A"], ["KEY A", "KEY B"]):
            self.assertEqual(
                scope["F"]["repetition"](history), scope["J"]["repetition"](history)
            )
        loop = ["KEY A", "KEY A"]
        self.assertNotEqual(
            scope["F"]["repetition"](loop), scope["J"]["repetition"](loop)
        )
        self.assertEqual(original.read_bytes(), data)
