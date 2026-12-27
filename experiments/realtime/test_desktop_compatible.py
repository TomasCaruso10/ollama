import json
import unittest

from desktop_chat import read_output
from desktop_compatible import compatible_request, translated


def event(text, finish=None):
    item = {
        "delta": {"content": text, "reasoning": "not forwarded"},
        "finish_reason": finish,
    }
    return b"data: " + json.dumps({"choices": [item]}).encode() + b"\n"


class CompatibleTest(unittest.TestCase):
    def test_request(self):
        q = {"goal": "acción", "size": [800, 600], "past": ["KEY F2"]}
        packet = compatible_request(q, "abc", "another-model")
        self.assertEqual(packet["model"], "another-model")
        self.assertIn("acción", packet["messages"][1]["content"][1]["text"])
        self.assertEqual(
            "data:image/jpeg;base64,abc",
            packet["messages"][1]["content"][0]["image_url"]["url"],
        )
        self.assertNotIn("tools", packet)

    def test_clean_termination(self):
        data = [
            b":comment\n",
            b"\n",
            event('{"action":"'),
            event('WRONG"}', "stop"),
            b"data: [DONE]\n",
        ]
        rows = list(translated(data))
        self.assertNotIn("not forwarded", " ".join(rows))
        self.assertEqual(
            read_output(rows, lambda: True, lambda _: None),
            {"reason": "stop", "text": "WRONG"},
        )
        self.assertEqual(
            read_output(rows, lambda: False, lambda _: None)["reason"], "cancelled"
        )

    def test_incomplete(self):
        for data in [
            [event("text", "stop")],
            [b"data: [DONE]"],
            [event("", "stop"), event("a")],
            [b"data: {}"],
            [b"data: bad"],
        ]:
            with self.assertRaises((ValueError, EOFError)):
                list(translated(data))
        ceiling = [event('{"action":"DONE"}', "length"), b"data: [DONE]"]
        self.assertEqual(
            read_output(translated(ceiling), lambda: True, lambda _: None)["reason"],
            "incomplete",
        )
