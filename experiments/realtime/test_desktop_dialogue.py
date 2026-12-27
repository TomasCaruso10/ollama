import unittest

from desktop_chronology import context
from desktop_dialogue import Dialogue, memo
from desktop_reactive import turn_payload
from desktop_reserve import identical


class Conversation(unittest.TestCase):
    def test_newer_and_same_order(self):
        d = Dialogue()
        d.close(1, "one", 2, 1)
        self.assertFalse(d.earlier(1))
        d.close(1, "one", 3, 2)
        first = d.earlier(2)
        self.assertEqual([x["ticket"] for x in first], [3])
        for i in range(2, 7):
            d.close(i, f"{i}", 2 + i, i + 1)
        self.assertEqual([x["seq"] for x in d.earlier(7)], [4, 5, 6])
        self.assertEqual(len(first), 1)
        self.assertFalse(Dialogue().earlier(8))
        with self.assertRaises(ValueError):
            d.close(6, "different", 12, 13)
        with self.assertRaises(ValueError):
            d.close(2, "older", 12, 13)

    def test_public_not_current(self):
        from desktop_chat import packet
        from desktop_compatible import compatible_request

        d = Dialogue()
        d.close(2, 'Nota "Pampa"', 7, 2)
        q = {
            "past": ["KEY a", "DONE"],
            "id": 9,
            "seq": 5,
            "size": [800, 600],
            "partial": [],
            "goal": "Actual",
            "turns": d.earlier(5),
        }
        s = context(q)
        rendered = packet(q, "jpeg")["messages"][-1]["content"]
        self.assertEqual(
            rendered,
            compatible_request(q, "jpeg", "model")["messages"][-1]["content"][1][
                "text"
            ],
        )
        self.assertLess(rendered.index("Pampa"), rendered.index("Actual"))
        self.assertLess(s.index("Pampa"), s.index("Actual"))
        staged = turn_payload(q, "minimal", chronological=True)
        self.assertEqual(staged["text"], s)
        self.assertEqual(
            staged, turn_payload(dict(q, seq=6), "minimal", chronological=True)
        )
        self.assertTrue(identical(q, dict(q, seq=8)))
        self.assertFalse(identical(q, dict(q, turns=[])))
        self.assertFalse(memo(dict(q, turns=[])))
        self.assertNotIn("Pampa", context(dict(q, turns=[])))
        for corrupt in [
            {"seq": 5},
            {"ticket": 9},
            {"after": 1},
            {"after": 3},
            {"after": False},
            {"guess": "secret"},
        ]:
            with self.assertRaises(ValueError):
                memo(dict(q, turns=[{**q["turns"][0], **corrupt}]))
        with self.assertRaises(ValueError):
            memo(dict(q, turns=q["turns"] * 4))
