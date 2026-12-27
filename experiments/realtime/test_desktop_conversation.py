import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_conversation import (
    REFERENCE,
    SESSIONS,
    Speaker,
    boundary,
    drafts,
    experiment,
)
from desktop_input import TextInput
from desktop_lab import PROGRAMS


class Stimulus(unittest.TestCase):
    def test_drafts(self):
        for tag in list(REFERENCE) + list(SESSIONS):
            app, _, lines = experiment(tag)
            self.assertIn(app, PROGRAMS)
            self.assertLess(sum(t for _, _, t in lines), 850)
            for q, kind, _ in lines:
                stages = drafts(q)
                self.assertEqual(stages[-1][0], q)
                self.assertTrue(all(q.startswith(s) for s, _ in stages))
                self.assertIn(kind, ["token", "typing", "prefill", "idle"])
                if tag in REFERENCE and q == lines[-1][0]:
                    self.assertNotIn(REFERENCE[tag][0], q)
                    self.assertNotIn(REFERENCE[tag][1], q)
        self.assertEqual(boundary("typing", "execute", {"op": "TYPE"}), "typing")
        self.assertIsNone(boundary("typing", "execute", {"op": "CLICK"}))
        self.assertIsNone(boundary("token", "result", {"text": "anything"}))

    def test_same_prompt_for_right_and_wrong_model_reply(self):
        batches = []
        for response in ("bravo", "bad"):
            with tempfile.TemporaryDirectory() as d:
                chan = TextInput()
                speaker = Speaker(Path(d), chan, experiment("north")[2])
                logs = iter(
                    [
                        [(0.0, "frame", {})],
                        [
                            (0.5, "input", {"seq": 4}),
                            (1.0, "result", {"text": response}),
                            (2.0, "idle", {}),
                        ],
                        [
                            (3.0, "input", {"seq": 8}),
                            (3.1, "ask", {"id": 2}),
                            (5.0, "first", {"id": 2}),
                        ],
                        [(6.0, "input", {"seq": 12}), (7.0, "idle", {})],
                    ]
                )
                with (
                    patch.object(speaker, "wait", return_value=None),
                    patch.object(
                        speaker.feed,
                        "read",
                        side_effect=lambda source=logs: iter(next(source)),
                    ),
                ):
                    speaker.drive()
                self.assertIsNone(speaker.error)
                self.assertEqual(
                    [r[3] for r in speaker.trace], ["idle", "token", "idle"]
                )
                batches.append([(r.kind, r.text) for r in chan.changes()])
        self.assertEqual(*batches)
        self.assertEqual(
            [k for k, _ in batches[0]],
            ["draft", "draft", "draft", "commit"] * 3 + ["stop"],
        )
