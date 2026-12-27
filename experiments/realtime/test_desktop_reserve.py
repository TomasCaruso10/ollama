import hashlib
import unittest

from desktop_reserve import ReserveBridge
from desktop_wire import FrameCodec
from test_desktop_reactive import Port


class SpeculativeTest(unittest.TestCase):
    def setUp(self):
        self.wire = Port()
        self.link = Port()
        self.rt = ReserveBridge(self.wire, self.link, lambda q: q["goal"], effort="low")
        self.codec = FrameCodec()
        self.sha = hashlib.sha256(b"first").hexdigest()
        self.view(1)
        self.q = {
            "id": 5,
            "idx": 1,
            "seq": 6,
            "size": [800, 600],
            "past": [],
            "partial": [],
            "goal": "Texto",
        }
        self.rt.desktop(dict(self.q, event="reserve", sha=self.sha))
        self.rt.event({"event": "accepted", "id": 5, "frame": 1})
        self.rt.event({"event": "working", "id": 5, "frame": 1})
        self.ask = dict(self.q, idx=2, reserved_idx=1, event="ask", seq=7)
        self.view(2)
        self.result = {
            "event": "result",
            "frame": 1,
            "id": 5,
            "body": {"step": 1, "finish": "eos", "eos": True, "message": "KEY A"},
        }

    def view(self, n):
        self.rt.desktop(
            dict(event="frame", idx=n, sha=self.sha, **self.codec.pack(b"first"))
        )
        self.rt.event({"event": "observed", "frame": n, "sha256": self.sha})

    def test_reuse(self):
        self.rt.event({"event": "staged", "id": 5, "frame": 1})
        self.assertEqual(["seen", "seen"], [r["event"] for r in self.wire.messages])
        self.rt.desktop(self.ask)
        self.assertEqual("commit", self.link.messages[-1]["event"])
        self.rt.event({"event": "committed", "id": 5, "frame": 2, "sha256": self.sha})
        self.rt.event(
            {
                "event": "step",
                "id": 5,
                "frame": 1,
                "body": {"step": 0, "finish": "", "eos": False},
            }
        )
        self.rt.event(self.result)
        last = self.wire.messages[-1]
        self.assertEqual(
            ("held", 2, "KEY A"), (last["route"], last["idx"], last["text"])
        )
        self.assertFalse(self.rt.candidates)
        self.assertFalse(self.rt.jobs)

    def test_reject(self):
        for change in [
            {"seq": 8},
            {"goal": "texto"},
            {"goal": "Texto "},
            {"partial": [1]},
            {"size": [640, 480]},
            {"idx": 1},
            {"past": ["KEY A"]},
            {"id": 6},
        ]:
            with self.assertRaises(ValueError):
                self.rt.desktop({**self.ask, **change})
        with self.assertRaises(ValueError):
            self.rt.event(self.result)
        with self.assertRaises(ValueError):
            self.rt.desktop({"event": "frame", "idx": 3, "sha": "bad"})
        self.assertEqual(["seen", "seen"], [r["event"] for r in self.wire.messages])

    def test_cancel_already_evaluated(self):
        self.rt.event({"event": "staged", "id": 5, "frame": 1})
        self.rt.desktop({"event": "withdraw", "id": 5})
        self.rt.event({"event": "discard", "id": 5, "frame": 1})
        self.assertEqual("retired", self.wire.messages[-1]["event"])
        self.assertFalse(self.rt.candidates)
        with self.assertRaises(ValueError):
            self.rt.desktop(self.ask)

    def test_revoke_in_flight(self):
        self.rt.desktop(self.ask)
        self.rt.desktop({"event": "cancel", "id": 5})
        self.rt.event({"event": "committed", "id": 5, "frame": 2, "sha256": self.sha})
        self.rt.event({"event": "discard", "id": 5, "frame": 1})
        last = self.wire.messages[-1]
        self.assertEqual(("cancelled", None), (last["reason"], last["text"]))
        self.assertFalse(self.rt.jobs)
