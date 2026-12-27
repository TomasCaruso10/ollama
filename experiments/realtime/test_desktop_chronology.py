import json
import unittest

from desktop_chronology import context, ordered


class InputLedger(unittest.TestCase):
    def test_draft_matches_newer_confirmed_observation(self):
        from desktop_reactive import turn_payload
        from desktop_reserve import ReserveBridge
        from test_desktop_reactive import Port

        a = ReserveBridge(
            Port(), Port(), lambda p: p["goal"], effort="low", chronological=True
        )
        staged = a.encode(dict(self.q, idx=2, seq=3))
        fresh = turn_payload(dict(self.q, idx=5, seq=4), "low", chronological=True)
        self.assertEqual(staged, fresh)
        self.assertEqual(staged["text"], context(self.q))
        self.assertNotEqual(staged, turn_payload(self.q, "low"))
        self.assertNotEqual(a.encode(dict(self.q, partial=[])), staged)
        with self.assertRaises(ValueError):
            ReserveBridge(Port(), Port(), lambda q: "", chronological=True)

    def setUp(self):
        self.a = {"after": 1, "op": "TYPE", "events": 4, "sent": "Ab "}
        self.b = {"after": 1, "op": "DRAG", "events": 3}
        self.q = {
            "size": [800, 600],
            "id": 304,
            "past": ["KEY CTRL+A", "TYPE L", "KEY CTRL+S", "KEY CTRL+S"],
            "partial": [self.a, self.b],
            "goal": "Un pedido",
        }

    def test_interleaved(self):
        before = json.dumps(self.q)
        log = ordered(self.q)
        self.assertEqual(
            log, ["KEY CTRL+A", self.a, self.b, "TYPE L", "KEY CTRL+S", "KEY CTRL+S"]
        )
        result = context(self.q)
        self.assertLess(result.index("DRAG"), result.index("TYPE L"))
        self.assertIn('"Ab "', result)
        self.assertEqual(result.count("KEY CTRL+S"), 2)
        self.assertLess(result.rindex("CTRL+S"), result.index("Un pedido"))
        self.assertEqual(json.dumps(self.q), before)

    def test_cut_without_pulses(self):
        self.assertEqual(ordered(dict(self.q, past=[], partial=[])), [])
        self.assertEqual(
            ordered(dict(self.q, past=[], partial=[dict(self.a, after=0)]))[0]["sent"],
            "Ab ",
        )

    def test_bounded_window(self):
        items = [f"TYPE {x}" for x in range(50)]
        visible = context(dict(self.q, past=items))
        self.assertIn("20 earlier events omitted", visible)
        self.assertNotIn("TYPE 17", visible)
        self.assertIn("52. delivered", visible)
        self.assertEqual(len(items), 50)

    def test_invalid_data(self):
        for patches in [
            [self.a, dict(self.b, after=0)],
            [dict(self.b, sent="invented")],
            [dict(self.a, extra="hidden")],
            [dict(self.a, after=5)],
            [dict(self.a, after=False)],
            [dict(self.a, events=0)],
        ]:
            with self.assertRaises(ValueError):
                ordered(dict(self.q, partial=patches))
