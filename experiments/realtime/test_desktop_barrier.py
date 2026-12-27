import unittest

from desktop_reactive import Bridge
from test_desktop_reactive import Port


class Barrier(unittest.TestCase):
    def setUp(self):
        self.peer, self.link = Port(), Port()
        self.link.can_forget = True
        self.link.frame_cursor = 6
        self.link.job_cursor = 2
        self.link.nacks = set()
        self.b = Bridge(self.peer, self.link, None, effort="low", depth=2)
        self.b.latest = (6, "past")
        self.b.last_frame = 6
        self.b.highest = 4

    def reset(self):
        self.b.desktop({"event": "reset"})
        self.assertEqual([{"event": "forget"}], self.link.messages)
        self.assertFalse(self.peer.messages)

    def test_ack(self):
        self.reset()
        self.b.event({"event": "forgotten", "frame": 6, "id": 2})
        self.assertEqual(
            [{"event": "reset_ack", "cleared": [6, 2]}], self.peer.messages
        )
        self.assertIsNone(self.b.latest)
        self.assertEqual(6, self.b.last_frame)
        self.assertEqual(4, self.b.highest)
        self.assertIsNone(self.b.codec.last)
        with self.assertRaises(ValueError):
            self.b.event({"event": "forgotten", "frame": 6, "id": 2})

    def test_unknown(self):
        self.reset()
        for p in [
            {"event": "forgotten", "frame": 7, "id": 2},
            {"event": "forgotten", "frame": 6, "id": 4},
            {"event": "observed", "frame": 8},
        ]:
            with self.assertRaises(ValueError):
                self.b.event(p)
        with self.assertRaises(ValueError):
            self.b.desktop({"event": "end"})
        self.assertFalse(self.peer.messages)

    def test_old_binary(self):
        self.link.can_forget = False
        self.b.desktop({"event": "reset"})
        self.assertEqual([{"event": "reset_ack"}], self.peer.messages)
        self.assertFalse(self.link.messages)

    def test_initial(self):
        self.link.job_cursor = self.link.frame_cursor = 0
        self.reset()
        self.b.event({"event": "forgotten"})
        self.assertEqual(
            [{"event": "reset_ack", "cleared": [0, 0]}], self.peer.messages
        )

    def test_pending(self):
        self.b.pending[7] = "jpeg"
        with self.assertRaises(ValueError):
            self.b.desktop({"event": "reset"})
        self.assertFalse(self.link.messages)
