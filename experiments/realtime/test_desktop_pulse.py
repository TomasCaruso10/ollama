import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from desktop_pulse import GOAL, Project, cases, score
from desktop_pulse_pair import compare


class Timed(TestCase):
    def test_exact_pair_is_not_enough_to_prove_success(self):
        reference = {
            "frames": ["a", "x", "a"],
            "reference": [1, 2, 1],
            "past": ["DONE"],
            "answer": "CLICK",
            "finish": "stop",
        }
        self.assertTrue(all(compare(reference, reference).values()))
        for change in [{"frames": ["a", "b", "a"]}, {"past": ["WAIT"]}]:
            self.assertEqual(
                compare(reference, reference | change),
                {"full": False, "reference": True, "same": True},
            )
        self.assertFalse(compare(reference, None)["same"])
        self.assertFalse(compare(reference, reference | {"finish": "length"})["same"])

    def test_crossed_durations(self):
        for seed in (3677, 4211):
            for (k, n, c), (k2, m, d) in zip(
                cases(seed), cases(seed, "reverse"), strict=True
            ):
                self.assertEqual((k, c), (k2, d))
                self.assertEqual(5 - n if n else 0, m)
        with self.assertRaises(KeyError):
            cases(42, "faster")

    def test_unpredictable_trials_are_reproducible(self):
        self.assertEqual(cases(11), cases(11))
        self.assertNotEqual(cases(18), cases(11))
        self.assertEqual(len({code for _, _, code in cases(18)}), 6)
        self.assertTrue(all(code not in GOAL for _, _, code in cases(11)))

    def test_only_on_idle_without_edits(self):
        for length in (0, 1, 4):
            screen, channel, events = Mock(), Mock(), Mock()
            events.read.return_value = []
            p = Project(screen, channel, events, length)
            for _ in range(10):
                p.image()
            self.assertFalse(p.pages)
            events.read.return_value = [(1, "idle", {"reason": "done"})]
            p.image()
            events.read.return_value = []
            for _ in range(55):
                p.image()
            if length:
                self.assertEqual([v[0] for v in p.pages], [1, 0])
                self.assertEqual(p.pages[1][1] - p.pages[0][1], length)
            else:
                self.assertFalse(p.pages)
            channel.stop.assert_called_once()
            channel.submit.assert_not_called()
            self.assertEqual(screen.actor.mock_calls, [])

    @patch("desktop_pulse.reference_pixels", side_effect=lambda path, sha: sha)
    @patch("desktop_pulse.verify", return_value={"after_cancel": 0})
    def test_evidence_is_not_just_a_number(self, verified, pixels):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            home = d / "home"
            (home / "work").mkdir(parents=True)
            (home / "Referencia.txt").write_text("LISTO\n")
            (home / "Informe.txt").write_text("7986\n")
            (home / "work" / "note.txt").write_text("7986\n")
            (d / "cue.json").write_text(
                json.dumps({"offer": 2, "pages": [[1, 2, 1.0], [0, 3, 2.0]]})
            )
            body = {"changes": [2]}
            execute = [4.2, "execute", {"id": 3, "op": "TYPE", "args": ["7986"]}]
            records = [
                [0, "input", {"text": GOAL, "kind": "commit"}],
                [1, "frame", {"idx": 1, "captured": 1, "sha": "A"}],
                [1.5, "idle", {"observe": 1, "pulse": True}],
                [2, "frame", {"idx": 2, "captured": 2, "sha": "B"}],
                [2.1, "wake", {"new": 2}],
                [3, "frame", {"idx": 3, "captured": 3, "sha": "A"}],
                [3.1, "ask", {"idx": 3, "id": 3}],
                [4, "result", {"id": 3, "reason": "stop", "steps": [body]}],
                execute,
                [4.3, "executed", {"id": 3, "characters_sent": 4}],
            ]

            def check():
                (d / "events.jsonl").write_text(
                    "".join(json.dumps(x) + "\n" for x in records)
                )
                return score(d, 1, "7986", "pulse")["success"]

            self.assertTrue(check())
            body["changes"] = []
            self.assertFalse(check())
            body["changes"] = [2]
            execute[0] = 2.5
            self.assertFalse(check())
            execute[0] = 4.2
            records[-1][-1]["characters_sent"] = 3
            self.assertFalse(check())
            with self.assertRaisesRegex(ValueError, "bad clock"):
                score(d, 4, "7986", "pulse")
            with self.assertRaisesRegex(ValueError, "mixed policies"):
                score(d, 1, "7986", "stable")
