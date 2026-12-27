import hashlib
import threading
import unittest
from collections import deque

from desktop_baton import evidence, with_baton
from desktop_handoff import Handoff
from desktop_session import VisualSession
from desktop_window import Window, verify_transfer, verify_window
from test_desktop_baton import Basic, jpeg, turn


def digest(i):
    return hashlib.sha256(bytes([i])).hexdigest()


class Session:
    can_window = True

    def __init__(self):
        self.frame_cursor = self.job_cursor = self.active = 0
        self.queue = deque()
        self.nacks = set()
        self.lock = threading.Lock()
        self.corrupt = None
        self.cuts = []
        self.calls = []

    def send(self, op, **data):
        self.calls.append((op, data))
        if op == "forget":
            self.queue.append(
                {
                    "event": "forgotten",
                    "id": self.job_cursor,
                    "frame": self.frame_cursor,
                }
            )
        elif op == "observe":
            n = self.frame_cursor = data["frame"]
            self.queue.append(
                {
                    "event": "observed",
                    "frame": n,
                    "sha256": data["payload"]["sha256"]
                    if self.corrupt != "sha"
                    else "",
                }
            )
        elif op == "next":
            n = data["frame"]
            k = data["payload"]["changes"]
            ticket = self.job_cursor = data["id"]

            def result(event, **fields):
                self.queue.append({"event": event, "frame": n, "id": ticket, **fields})

            result("accepted")
            result("step", body={"step": 0, "finish": "", "eos": False})
            result(
                "result",
                body={
                    "step": 1,
                    "finish": "eos",
                    "eos": True,
                    "message": "CLICK",
                    "changes": list(range(n - k, n))
                    if self.corrupt != "order"
                    else [0],
                },
            )
        else:
            raise ValueError("bad operation")

    def receive(self):
        return self.queue.popleft()

    def interrupt(self):
        if self.active:
            self.cuts.append(self.active)


class DesktopWindowTest(unittest.TestCase):
    def setUp(self):
        self.link = Session()
        self.backend = Window(self.link)
        self.trace = []

    def test_fresh_order(self):
        for i in range(3):
            obs = tuple(map(jpeg, range(i)))
            answer = self.backend.run(
                turn(i + 1), jpeg(3), lambda: True, self.trace.append, prior_views=obs
            )
            self.assertEqual(answer, {"text": "CLICK", "reason": "stop"})
            verify_window(self.trace, [digest(k) for k in range(i)] + [digest(3)])
        self.assertEqual(
            [op for op, _ in self.link.calls],
            [
                "forget",
                "observe",
                "next",
                "forget",
                "observe",
                "observe",
                "next",
                "forget",
                "observe",
                "observe",
                "observe",
                "next",
            ],
        )

    def test_order_rejects(self):
        for fault in ("sha", "order"):
            self.link.corrupt = fault
            with self.assertRaises(ValueError):
                self.backend.run(
                    turn(3),
                    jpeg(4),
                    lambda: True,
                    self.trace.append,
                    prior_views=(jpeg(2),),
                )
            self.assertFalse(self.link.active)
        with self.assertRaises(ValueError):
            self.backend.run(
                turn(4), jpeg(7), lambda: True, self.fail, prior_views=("",) * 3
            )

    def test_cancel(self):
        backend = Handoff(
            with_baton(
                {"mlx": self.backend, "compatible": Basic()},
                "mlx",
                "compatible",
                1,
                "off",
            ),
            "mlx",
            "compatible",
        )

        def withdraw(step):
            self.trace.append(step)
            backend.interrupt()

        reply = backend.run(turn(1), jpeg(0), lambda: not self.trace, withdraw)
        self.assertEqual(self.link.cuts, [1])
        self.assertEqual(reply, {"text": None, "reason": "cancelled"})
        self.assertFalse(self.link.active)
        self.assertFalse(self.link.queue)

    def test_import(self):
        decoder = Handoff(
            with_baton(
                {"mlx": self.backend, "ollama": Basic()}, "ollama", "mlx", 1, "anchor"
            ),
            "ollama",
            "mlx",
        )
        a = turn(1)
        b = turn(2, 1, ["WAIT"])
        records = []
        for item in (a, b):
            trace = []
            k = item["id"]
            ans = decoder.run(item, jpeg(k), lambda: True, trace.append)
            records += [
                (1, "frame", {"idx": item["idx"], "sha": digest(k)}),
                (2, "ask", item),
                (3, "result", dict(ans, id=k, steps=trace)),
                (4, "executed", {"id": k, "seq": 1}),
            ]
        self.assertEqual(evidence(records, "anchor")["earlier_views"], 1)
        event = records[-2][2]

        def check(executed, revoked):
            verify_transfer(
                2,
                event,
                {1: (0, a), 2: (0, b)},
                {2: (digest(1),), 4: (digest(2),)},
                executed,
                revoked,
            )

        check([1], set())
        for queue, withdrawn in [([], set()), ([1], {1})]:
            with self.assertRaises(ValueError):
                check(queue, withdrawn)
        event["route"] = "revise"
        with self.assertRaises(ValueError):
            check([1], set())
        del event["route"]
        trace[-1]["window"][0][1] = digest(7)
        with self.assertRaises(ValueError):
            check([1], set())
        with self.assertRaises(ValueError):
            evidence(records, "anchor")

    def test_no_combined_negotiation(self):
        for ep, rewind in (("session", False), ("converse", True)):
            with self.assertRaises(ValueError):
                VisualSession(1, endpoint=ep, window=True, rewind=rewind)
        with self.assertRaises(ValueError):
            verify_window(
                [{"window": [[82, "a"], [84, "b"]], "changes": [82]}], ["a", "b"]
            )
