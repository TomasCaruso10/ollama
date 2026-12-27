import io
import json
import threading
import unittest

from desktop_session import TextLead, VisualSession, lead_prefix
from incremental import incremental


class SessionTest(unittest.TestCase):
    def test_terra_binding(self):
        from unittest.mock import Mock

        from desktop_reactive import turn_payload

        turn = turn_payload(
            {"goal": "Una ficha", "size": [800, 600], "past": ["WAIT"]}, "none"
        )
        turn.update(depth=1, after=2, scope="test", changes=2)
        link = VisualSession.__new__(VisualSession)
        link.provider = "terra"
        link.conn = Mock()
        for op in ("next", "stage", "commit"):
            link.send(op, id=3, frame=4, payload=turn)
            wire = json.loads(link.conn.send.call_args.args[0].split(b"\r\n")[1])
            self.assertEqual(wire["payload"], turn | {"kind": "terra", "budget": 192})
            self.assertEqual(turn["kind"], "inkling2")
            self.assertEqual(turn["budget"], 512)
        link.send("revise", id=4, parent=3, frame=5)
        self.assertEqual(
            json.loads(link.conn.send.call_args.args[0].split(b"\r\n")[1]),
            {"op": "revise", "id": 4, "parent": 3, "frame": 5},
        )

    def test_terra_rejects_non_native_turn(self):
        link = VisualSession.__new__(VisualSession)
        link.provider = "terra"
        for bad in ({"kind": "other"}, {"kind": "inkling2", "effort": "minimal"}):
            with self.assertRaises(ValueError):
                link.send("next", id=1, frame=1, payload=bad)
        with self.assertRaises(ValueError):
            VisualSession(1, provider="terra", endpoint="session")
        with self.assertRaises(ValueError):
            VisualSession(1, provider="other", endpoint="converse")

    def test_prefix(self):
        question = "Editá carpeta [img-0] acá."
        old = incremental(["first"], question)
        new = incremental(["second"], question)
        p = lead_prefix(old)
        self.assertEqual(p, lead_prefix(new))
        self.assertIn(question, p["Prompt"])
        self.assertTrue(p["text_prefix"] and p["prepare_only"])
        self.assertNotIn("Media", p)
        old["Media"][0]["tag_offsets"][0] += 2
        with self.assertRaises(ValueError):
            lead_prefix(old)

    def test_no_old_pixels(self):
        items = []

        class Link:
            ticket = 1

            def exchange(self, payload, live, progress=None):
                items.append(payload)
                if len(items) == 1:
                    return [{"tokens": 30, "text_prefix": True}]
                return [
                    {"step": 0, "message": "FIRST\n", "finish": "stop", "eos": False}
                ]

        engine = TextLead.__new__(TextLead)
        engine.question = lambda q: q["goal"]
        engine.link = Link()
        result = engine.bind(
            {"goal": "orden"},
            "first",
            lambda *_: "second",
            lambda: True,
            lambda _: None,
        )
        self.assertEqual(result["text"], "FIRST")
        self.assertNotIn("Media", items[0])
        self.assertEqual([m["data"] for m in items[1]["Media"]], ["second"])

    def test_stale_record(self):
        def link_with(rows):
            c = VisualSession.__new__(VisualSession)
            c.lock = threading.Lock()
            c.active = c.ticket = c.cancelled = 0
            c.ack_count = 0
            c.nacks = set()
            c.send = lambda *a, **k: None
            c.response = io.BytesIO(
                b"".join(json.dumps(x).encode() + b"\n" for x in rows)
            )
            return c

        accept = {"event": "accepted", "id": 1}
        for rows in [
            [accept, {"event": "step", "id": 0}],
            [accept, {"event": "result", "id": 1, "body": {"finish": ""}}],
            [accept, accept],
            [accept, {"event": "cancel_ack", "id": 1}],
        ]:
            with self.assertRaises(ValueError):
                link_with(rows).exchange({"stream_steps": 3}, lambda: True)
        with self.assertRaises(EOFError):
            link_with([accept]).exchange({}, lambda: True)
