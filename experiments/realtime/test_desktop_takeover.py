import unittest

from desktop_takeover import NEW, OLD, inspect


class PointerAudit(unittest.TestCase):
    def test_view_hash_and_timestamp_integrity(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from desktop_takeover import read_view, window

        key = "6" * 64
        trace = [(5.0, "motion", {})] + [
            (n / 5, "panel", {"idx": n + 1, "at": n / 5, "sha": key}) for n in range(66)
        ]
        frames = list(window(trace))
        self.assertEqual(len(frames), 120)
        self.assertTrue(all(p["at"] <= t + 5 for t, p in frames))
        self.assertEqual(frames[40][0], 0)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / (key + ".png")
            file.write_bytes(b"one")
            item = frames[0][1]
            self.assertRaises(ValueError, read_view, root, item)
            item["png"] = hashlib.sha256(b"one").hexdigest()
            self.assertEqual(read_view(root, item), b"one")
            file.write_bytes(b"two")
            self.assertRaises(ValueError, read_view, root, item)
        self.assertRaises(ValueError, list, window(trace[:-1]))

    def setUp(self):
        self.motion = [
            (
                3.01,
                "motion",
                {"stamp": 103, "ack": 103.001, "value": "type", "requested": "type"},
            )
        ]
        self.rows = [
            (0, "goal", {"monotonic_origin": 100}),
            (1, "input", {"seq": 4, "kind": "commit", "text": OLD, "received": 1}),
            (1.1, "ask", {}),
            (3.01, "input", {"seq": 5, "kind": "draft", "text": "", "received": 3.002}),
            (
                3.02,
                "interrupted",
                {
                    "seq": 4,
                    "physical_events": 8,
                    "characters_sent": 7,
                    "first_press": 2.9,
                    "last_press": 2.99,
                },
            ),
            (3.1, "frame", {}),
            (4.02, "input", {"seq": 6, "kind": "commit", "text": NEW, "received": 4}),
            (4.1, "ask", {}),
        ]

    def test_two_clocks(self):
        facts = inspect(self.rows, self.motion)
        self.assertEqual(facts["withdraw_ms"], 2)
        self.assertEqual(facts["previous_last_ms"], -10)
        self.assertEqual(facts["interrupted_characters"], [7])
        self.assertEqual(facts["frames_paused"], 1)

    def test_does_not_hide_input_during_transport(self):
        self.rows[4][2]["last_press"] = 3.001
        self.assertEqual(inspect(self.rows, self.motion)["previous_last_ms"], 1)
        self.rows[4][2]["last_press"] = 3.003
        self.assertRaises(ValueError, inspect, self.rows, self.motion)

    def test_reject_active_during_pause(self):
        self.rows.insert(5, (3.06, "ask", {}))
        self.assertRaises(ValueError, inspect, self.rows, self.motion)

    def test_missing_pause_or_multiple_motions(self):
        self.assertRaises(ValueError, inspect, self.rows, self.motion * 2)
        self.assertRaises(
            ValueError, inspect, self.rows[:3] + self.rows[4:], self.motion
        )
