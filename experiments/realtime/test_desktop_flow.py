import time
import unittest
from unittest.mock import patch

import test_desktop_integration as transport
from desktop_flow import Flight
from desktop_input import TextInput
from desktop_wire import Wire


class FlowTest(unittest.TestCase):
    def test_lease_not_rearmed(self):
        link = Flight(2, ttl=1.0)
        now = 1
        link.sent(1, "a", 1)
        lease = link.lease(lambda: True, lambda: now)
        self.assertTrue(lease())
        link.sent(2, "a", 1.1)
        self.assertFalse(link.room())
        with self.assertRaises(BufferError):
            link.sent(3, "a", 1.3)
        with self.assertRaises(ValueError):
            link.seen(2, "a")
        with self.assertRaises(ValueError):
            link.seen(1, "z")
        now = 2.05
        self.assertFalse(lease())
        self.assertEqual(link.transition(now), "stalled")
        link.seen(1, "a")
        link.seen(2, "a")
        self.assertIsNone(link.transition(now))
        link.sent(3, "b", 2.3)
        link.seen(3, "b")
        now = 2.4
        self.assertEqual(link.transition(now), "resumed")
        self.assertFalse(lease())
        self.assertTrue(link.lease(lambda: True, lambda: now)())

    def test_blocked_sender(self):
        text = TextInput()
        text.submit("commit", "A")
        original = Wire.send
        received = []

        def stall(wire, event, **kw):
            if event == "frame" and kw["idx"] == 5:
                time.sleep(7.0)
            return original(wire, event, **kw)

        class Synthetic:
            def run(self, q, jpeg, live, progress):
                received.append(q["id"])
                progress({})
                if len(received) == 1:
                    time.sleep(2.5)
                    return {"reason": "stop", "text": "CLICK 100 10"}
                return {"reason": "stop", "text": "DONE"}

        with patch.object(Wire, "send", stall):
            report, lines = transport.MonitorTest().run_lab(
                Synthetic(), text, lambda s, a, p: p()
            )
        self.assertEqual(report["stalls"], 1)
        self.assertGreater(report["local_only"], 45)
        self.assertEqual(report["executed"], ["DONE"])
        self.assertEqual(report["after_cancel"], 0)
        self.assertEqual(report["cancelled"], 1)
        self.assertEqual(received, [1, 2])
        end = next(t for t, k, p in lines if k == "resumed")
        self.assertGreater(
            next(t for t, k, p in lines if k == "ask" and p["id"] == 2), end
        )
