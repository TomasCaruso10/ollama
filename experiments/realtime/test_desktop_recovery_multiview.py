import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from desktop_recovery_glance import observe
from desktop_recovery_multiview import TAGS, schedule, validate
from desktop_window import Window
from test_desktop_window import Session, digest, jpeg


class Multiview(unittest.TestCase):
    def test_each_state_in_each_condition_once(self):
        rows = [
            [str(i), "state", "local", str(i) + "a", str(i) + "b", "text"]
            for i in range(32)
        ]
        groups = defaultdict(set)
        for tag in TAGS:
            batch = list(schedule(rows, tag))
            self.assertEqual([r[0] for r in batch], list(range(1, 33)))
            self.assertEqual(len({r[1] for r in batch}), 32)
            self.assertLessEqual(max(Counter(r[3] for r in batch).values()), 12)
            for _, n, _, k, _, views, text in batch:
                groups[n].add(k)
                self.assertEqual(text, "text")
                self.assertEqual(
                    views,
                    {"A": [n + "b"], "B": [n + "a", n + "b"], "C": [n + "b", n + "b"]}[
                        k
                    ],
                )
        self.assertEqual(len(groups), 32)
        self.assertTrue(all(v == set("ABC") for v in groups.values()))

    def test_receipts_and_invalid_actions(self):
        adapter = Window(Session())
        msg = {
            "index": 1,
            "event": "check",
            "text": "request",
            "images": [jpeg(2), jpeg(3)],
        }
        item = observe(adapter, msg, 1)
        current = [digest(2), digest(3)]
        self.assertEqual(validate(item, 1, current, "request", 1), "INVALID")
        for images, text, offset in [
            (current[::-1], "request", 1),
            (current[:1], "request", 1),
            (current, "other", 1),
            (current, "request", 2),
        ]:
            with self.assertRaises(ValueError):
                validate(item, 1, images, text, offset)
        for update in ({"label": "SAVE"}, {"images": []}, {"index": 0}):
            with self.assertRaises(ValueError):
                observe(adapter, msg | update, 1)

    def test_actual_overlay_is_classifier_only(self):
        src = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            for module, patch in (("window", "glance"), ("reflect", "audit")):
                file = "desktop_" + module + ".py"
                (Path(d) / file).write_bytes((src / file).read_bytes())
                subprocess.run(
                    ["git", "apply", "--no-index", "-"],
                    cwd=d,
                    check=True,
                    input=(src / ("desktop_recovery_" + patch + ".patch")).read_bytes(),
                )
            script = """import sys,json
sys.path.insert(1,sys.argv[1])
from desktop_recovery_glance import identity,observe
from test_desktop_window import Session,jpeg
from desktop_window import Window
identity()
link=Session()
peer=Window(link)
for n,views in enumerate(((2,),(1,2),(2,2)),1):
    observe(peer,{"index":n,"event":"check","text":"same","images":[jpeg(i) for i in views]},n)
print(json.dumps([v["payload"] for k,v in link.calls if k=="next"]))
"""
            raw = subprocess.check_output(
                [sys.executable, "-B", "-c", script, str(src)], cwd=d
            )
            turns = json.loads(raw)
            self.assertEqual([v.pop("changes") for v in turns], [0, 1, 1])
            self.assertEqual(turns, [turns[0]] * 3)
            self.assertEqual(
                (
                    turns[0]["text"],
                    turns[0]["field"],
                    turns[0]["effort"],
                    turns[0]["budget"],
                ),
                ("same", "targets", "minimal", 512),
            )
            self.assertIn("Never issue an action.", turns[0]["system"])
