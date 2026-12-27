import base64
import hashlib
import threading
import unittest

from desktop_relay import Local, Relay, Route
from desktop_wire import FrameCodec
from test_desktop_reactive import Port


class Side:
    def __init__(self):
        self.gate = threading.Event()
        self.gate.set()
        self.answer = {"reason": "stop", "text": "WRONG"}
        self.last = None
        self.mutate = False

    def run(self, request, jpeg, live, progress):
        self.last = (request, base64.b64decode(jpeg))
        progress(
            {
                "delta": 1,
                "message": "private",
                "text": "unconfirmed",
                "reasoning": "ignored",
            }
        )
        if not self.gate.wait(3):
            raise RuntimeError()
        if self.mutate:
            request["past"].append("KEY a")
        # Deliberately ignore cancellation and return late.
        return self.answer


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.peer = Port()
        self.link = Port()
        self.side = Side()
        self.board = Relay(
            self.peer, self.link, {"chat": self.side}, ["mlx", "chat", "mlx"]
        )
        self.codec = FrameCodec()
        self.idx = 0
        self.show()

    def show(self):
        self.idx += 1
        image = f"image {self.idx}".encode()
        sha = hashlib.sha256(image).hexdigest()
        self.board.desktop(
            dict(event="frame", idx=self.idx, sha=sha, **self.codec.pack(image))
        )
        self.board.event({"event": "observed", "frame": self.idx, "sha256": sha})

    def tearDown(self):
        self.side.gate.set()
        self.board.close()

    def request(self, key, seq, **kw):
        job = {
            "event": "ask",
            "id": key,
            "idx": self.idx,
            "seq": seq,
            "size": [650, 450],
            "goal": "task " + str(seq),
            "past": [],
            "partial": [],
        }
        self.board.desktop({**job, **kw})

    def new(self):
        self.request(1, 1)
        self.board.event({"id": 1, "event": "accepted", "frame": 1})
        self.board.desktop({"event": "cancel", "id": 1})
        self.show()
        self.request(2, 5)

    def relay(self, event):
        msg = self.board.wire.buf.get(timeout=3)
        self.assertIsInstance(msg, Local)
        self.assertEqual(event, msg["event"])
        self.board.desktop(msg)

    def test_relay_bad_action(self):
        self.new()
        self.assertEqual(
            ["observe", "next", "cancel", "observe"],
            [i["event"] for i in self.link.messages],
        )
        self.board.event({"id": 1, "event": "discard", "frame": 1})
        self.relay("chunk")
        self.show()
        self.relay("answer")
        result = self.peer.messages[-1]
        self.assertEqual("WRONG", result["text"])
        self.assertEqual("chat", result["steps"][0]["provider"])
        self.assertEqual([2, 3], self.board.overlap[-1])
        self.assertEqual(b"image 2", self.side.last[1])
        self.assertNotIn("private", str(result))
        self.assertNotIn("unconfirmed", str(result))
        self.assertNotIn("ignored", str(result))

    def test_late_never_steals_live_route(self):
        self.side.gate.clear()
        self.new()
        self.relay("chunk")
        self.board.desktop({"event": "cancel", "id": 2})
        self.show()
        self.request(3, 6)
        self.assertEqual("next", self.link.messages[-1]["event"])
        self.assertEqual(3, self.link.messages[-1]["id"])
        self.assertEqual(1, sum(m["event"] == "cancel" for m in self.link.messages))
        self.side.gate.set()
        self.relay("answer")
        row = self.peer.messages[-1]
        self.assertIsNone(row["text"])
        self.assertEqual("cancelled", row["reason"])
        self.assertIn(3, self.board.jobs)
        self.assertNotIn("task 5", str(self.link.messages[-1]))
        self.assertNotIn("WRONG", str(self.link.messages))

    def test_invalid_not_retried(self):
        self.side.answer = {"reason": "invalid", "text": "hmm"}
        self.new()
        self.relay("chunk")
        self.relay("answer")
        self.assertEqual("invalid", self.peer.messages[-1]["reason"])
        self.assertEqual("hmm", self.peer.messages[-1]["text"])
        self.assertEqual(1, sum(m["event"] == "next" for m in self.link.messages))

    def test_mutation_rejected(self):
        self.side.mutate = True
        self.new()
        self.relay("chunk")
        self.relay("answer")
        self.assertEqual("error", self.peer.messages[-1]["reason"])
        self.assertNotIn("KEY a", str(self.peer.messages))

    def test_no_spoof(self):
        self.new()
        with self.assertRaises(ValueError):
            self.board.desktop(
                {"event": "answer", "id": 2, "reason": "stop", "text": "KEY a"}
            )
        with self.assertRaises(ValueError):
            self.request(3, 6)
        with self.assertRaises(ValueError):
            self.board.desktop({"event": "reset"})
        self.assertNotIn("KEY a", str(self.peer.messages))

    def test_ordinal_route(self):
        route = Route(["chat", "mlx"])
        self.assertEqual("chat", route.choose({"seq": 10, "goal": "A"}))
        self.assertEqual("chat", route.choose({"seq": 10, "goal": "A"}))
        with self.assertRaises(ValueError):
            route.choose({"seq": 10, "goal": "B"})
        for n in (15, 18):
            self.assertEqual("mlx", route.choose({"seq": n, "goal": "C"}))
        with self.assertRaises(ValueError):
            route.choose({"seq": 10, "goal": "A"})
        route.clear()
        self.assertEqual("chat", route.choose({"seq": 19, "goal": "D"}))
