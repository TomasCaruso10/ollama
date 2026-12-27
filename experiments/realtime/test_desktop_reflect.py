import unittest

from desktop_contract import select
from desktop_reactive import turn_payload
from desktop_reflect import Review, notice, repetition


class Feedback(unittest.TestCase):
    def setUp(self):
        self.review = Review()
        self.q = {
            "size": [800, 600],
            "past": [],
            "goal": "Pedido original",
            "focus": "pointer",
        }

    def feed(self, text, reason="stop"):
        return self.review.inspect({"text": text, "reason": reason}, self.q["size"])

    def test_no_completion(self):
        self.assertEqual(self.feed("CLICK"), ["invalid", 1])
        self.assertEqual(self.feed("KEY Enter", "length"), ["length", 2])
        self.assertIsNone(self.feed("MOVE 33 44"))
        self.assertIsNone(self.review.pending)
        self.assertEqual(self.feed("DONE"), ["verify", 3])
        self.assertEqual(self.feed("CLICK 800 125"), ["invalid", 4])
        self.assertIsNone(self.feed("CLICK"))
        self.assertIsNone(self.feed("DONE"))

    def test_only_format(self):
        for text in (
            "TYPE DONE",
            "TYPE 0000",
            "TYPE 0000",
            "WAIT",
            "KEY CTRL+A",
            "CLICK 35 20",
        ):
            self.assertIsNone(self.feed(text))
        for why in ("cancelled", "error", "other"):
            self.assertIsNone(self.feed("DONE", why))
        self.assertEqual(self.feed("done"), ["verify", 1])

    def test_prompt_closed(self):
        self.assertEqual(
            select("reflect-journal2-anchor-minimal"),
            ("reflect", "journal2-anchor-minimal"),
        )
        for item in [
            ["inject", 1],
            ["invalid", True],
            ["verify", 0],
            ["length", 5],
            "verify",
            ["verify", 1, "extra"],
        ]:
            self.assertRaises(ValueError, notice, item)
        before = turn_payload(self.q, "minimal", contract="reflect")
        self.q["review"] = self.feed("DOUBLE")
        after = turn_payload(self.q, "minimal", contract="reflect")
        self.assertEqual(before["system"], after["system"])
        self.assertTrue(after["text"].startswith(before["text"]))
        self.assertNotIn("DOUBLE", after["text"])
        self.assertRaises(
            ValueError, turn_payload, self.q, "minimal", contract="device"
        )

    def test_repeat(self):
        self.assertFalse(repetition(["a", "b", "a"]))
        self.assertTrue(repetition(["a", "a"]))
        self.assertTrue(repetition(["a", "b", "a", "b"]))

    def test_initial_reading(self):
        from desktop_reflect import valid_card

        p = turn_payload(self.q, "minimal", contract="map")
        self.assertEqual(p["field"], "targets")
        self.assertEqual(p["text"], self.q["goal"])
        q = dict(self.q, targets="KEY Enter")
        a = turn_payload(q, "minimal", contract="map")
        self.assertEqual(a["field"], "action")
        self.assertIn("KEY Enter", a["text"])
        for s in ("", None, "x" * 1025, "<|", "    "):
            self.assertFalse(valid_card(s))
        self.assertRaises(
            ValueError,
            turn_payload,
            dict(self.q, past=["KEY Tab"]),
            "minimal",
            contract="map",
        )

    def test_device_pointer_is_only_last_destination(self):
        from desktop_reflect import pointer

        sent = ["CLICK 55 23", "DRAG 0 0 150 345", "KEY Enter", "TYPE MOVE 46 44"]
        value = pointer(sent, [800, 600])
        self.assertIn("x=150, y=345", value)
        self.assertNotIn("46", value)
        self.assertNotIn("55", value)
        for contract in ("aim", "map"):
            self.assertEqual(
                turn_payload(self.q, "minimal", contract=contract)["field"], "targets"
            )
            self.assertEqual(
                turn_payload(dict(self.q, targets="x"), "minimal", contract=contract)[
                    "field"
                ],
                "action",
            )

    def test_review_isolates_changes(self):
        q = dict(self.q, targets="alpha", past=["MOVE 123 20", "TYPE alpha"])

        def payload(c):
            return turn_payload(q, "minimal", contract=c)

        self.assertEqual(payload("proof"), payload("cursor"))
        q["review"] = ["verify", 1]
        self.assertNotEqual(payload("proof")["text"], payload("cursor")["text"])
        self.assertEqual(payload("proof")["system"], payload("cursor")["system"])
        self.assertNotIn("CTRL+S", payload("proof")["text"])
        self.assertIn("persistence", payload("proof")["text"])
