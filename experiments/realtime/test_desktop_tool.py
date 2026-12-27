import json
import unittest

from desktop_chat import read_output, tool_packet


class ToolTest(unittest.TestCase):
    def test_history_and_provider(self):
        q = {
            "size": [800, 600],
            "goal": "User instruction",
            "past": ["CLICK 51 18", "KEY Tab"],
        }
        data = tool_packet(q, "img", False, "local-vision")
        self.assertEqual(data["model"], "local-vision")
        self.assertEqual(
            [m.get("images") for m in data["messages"]], [None] * 5 + [["img"]]
        )
        self.assertEqual(
            [
                m["tool_calls"][0]["function"]["arguments"]["action"]
                for m in data["messages"]
                if m["role"] == "assistant"
            ],
            q["past"],
        )
        self.assertEqual(len(data["tools"]), 1)
        self.assertEqual(
            data["tools"][0]["function"]["parameters"]["properties"]["action"],
            {"type": "string"},
        )

    def test_one_event(self):
        def parse(calls, extra="", done="stop"):
            body = {"tool_calls": calls, "content": extra}
            events = [
                json.dumps({"message": body}),
                json.dumps({"done": True, "done_reason": done}),
            ]
            return read_output(events, lambda: True, lambda _: None, True)

        ok = {"function": {"name": "desktop", "arguments": {"action": "WRONG"}}}
        self.assertEqual(parse([ok]), {"reason": "stop", "text": "WRONG"})
        for bad in [
            [],
            [ok, ok],
            [{"function": {"name": "wrong", "arguments": {"action": "KEY A"}}}],
            [{"function": {"name": "desktop", "arguments": {"action": 5}}}],
            [{}],
        ]:
            self.assertEqual(parse(bad)["reason"], "invalid")
        self.assertEqual(parse([ok], extra="more")["reason"], "invalid")
        self.assertEqual(parse([ok], done="length")["reason"], "incomplete")
