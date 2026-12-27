import unittest

from desktop_handoff import public
from desktop_relay_audit import trace


class Audit(unittest.TestCase):
    def setUp(self):
        a = {
            "id": 15,
            "seq": 5,
            "size": [800, 600],
            "idx": 14,
            "goal": "paso",
            "past": [],
        }
        b = {**a, "seq": 7, "idx": 15, "id": 16, "goal": "otro"}
        self.stamp = {
            "provider": "sse",
            "turn": 2,
            "ticket": 16,
            "envelope": public(b, "b"),
        }
        self.discarded = {
            "id": 15,
            "idx": 14,
            "sha": "a",
            "reason": "cancelled",
            "steps": [],
            "text": None,
            "route": "mlx:next",
        }
        self.events = [
            (0, "input", {"kind": "commit", "seq": 5}),
            (0.1, "frame", {"idx": 14, "sha": "a"}),
            (0.2, "ask", a),
            (0.3, "input", {"kind": "draft", "seq": 6}),
            (0.4, "input", {"kind": "commit", "seq": 7}),
            (0.5, "frame", {"idx": 15, "sha": "b"}),
            (0.6, "ask", b),
            (
                0.7,
                "result",
                {
                    "id": 16,
                    "idx": 15,
                    "sha": "b",
                    "steps": [self.stamp],
                    "text": "KEY P",
                    "route": "sse:external",
                    "reason": "stop",
                },
            ),
            (0.8, "execute", {"id": 16}),
            (0.9, "result", self.discarded),
        ]
        self.plan = ["mlx", "sse"]

    def test_late(self):
        data = trace(self.events, self.plan)
        self.assertEqual([0, 1], [r["executed"] for r in data["turns"]])
        self.assertEqual(1, data["handoffs"])
        self.assertEqual(1, data["signed"])
        self.assertEqual(1, data["suppressed"])

    def test_altered(self):
        self.stamp["envelope"] = "a"
        with self.assertRaises(ValueError):
            trace(self.events, self.plan)

    def test_lie(self):
        self.stamp["provider"] = "mlx"
        with self.assertRaises(ValueError):
            trace(self.events, self.plan)

    def test_leak(self):
        self.discarded["text"] = "me"
        with self.assertRaises(ValueError):
            trace(self.events, self.plan)

    def test_ungranted(self):
        with self.assertRaises(ValueError):
            trace(self.events + [(1.0, "execute", {"id": 15})], self.plan)
