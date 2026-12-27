import base64
import hashlib
import queue
import threading
import unittest
from collections import deque
from unittest.mock import patch

from desktop_feed import FrameLink
from desktop_session import VisualSession


def fake():
    session = FrameLink.__new__(FrameLink)
    session.frames = threading.Condition()
    session.lock = threading.Lock()
    session.queue = queue.Queue(maxsize=136)
    session.waiting = {}
    session.recent = deque(maxlen=8)
    session.received = session.payloads = 0
    session.generating = session.expected = session.previous = session.broken = None
    session.frame_id = session.last_id = 0
    session.overlap = []
    return session


class FeedTest(unittest.TestCase):
    def test_transport(self):
        link = fake()
        payload = b"jpeg"
        key = hashlib.sha256(payload).hexdigest()
        media = [{"data": base64.b64encode(payload).decode()}]
        with patch.object(VisualSession, "send") as send:
            link.observe(1, key, payload)
            self.assertIn("jpeg", send.call_args.kwargs["payload"])
            link.record({"event": "observed", "frame": 1, "sha256": key})
            link.frame_id = 1
            link.send("next", id=2, payload={"Media": media})
            self.assertEqual(send.call_args.kwargs["frame"], 1)
            self.assertEqual(send.call_args.kwargs["payload"]["Media"][0]["data"], "")
            self.assertNotEqual(media[0]["data"], "")
            link.record({"event": "accepted", "id": 2, "frame": 1})
            link.record({"event": "step", "id": 2, "frame": 1})
            link.observe(2, key, payload)
            self.assertNotIn("jpeg", send.call_args.kwargs["payload"])
            link.record({"event": "observed", "frame": 2, "sha256": key})
            link.record({"event": "result", "id": 2, "frame": 1})
        self.assertEqual(link.barrier(), {"acks": 2, "jpeg": 1, "during": [[2, 2]]})
        self.assertTrue(link.queue.qsize() == 3)

    def test_bad_observation(self):
        link = fake()
        with self.assertRaises(ValueError):
            link.observe(1, "fake", b"bad")
        with self.assertRaises(ValueError):
            link.record({"event": "observed", "frame": 1})
        with self.assertRaises(ValueError):
            link.record({"event": "step", "id": 3, "frame": 2})
        link.expected = (4, 2)
        with self.assertRaises(ValueError):
            link.record({"event": "result", "id": 4, "frame": 3})
        with self.assertRaises(ValueError):
            link.send("next", id=2, payload={"Media": [{"data": ""}]})

    def test_eviction(self):
        link = fake()
        data = b"x"
        h = hashlib.sha256(data).hexdigest()
        with patch.object(VisualSession, "send"):
            for idx in range(1, 10):
                link.observe(idx, h, data)
            link.frame_id = 1
            with self.assertRaises(ValueError):
                link.send("next", id=1, payload={"Media": [{"data": "eA=="}]})
            with self.assertRaises(ValueError):
                link.record({"event": "observed", "frame": 5, "sha256": h})
            with self.assertRaises(ValueError):
                link.record({"event": "observed", "frame": 1, "sha256": "g" * 64})
            with self.assertRaises(BufferError):
                link.observe(1, h, data)
