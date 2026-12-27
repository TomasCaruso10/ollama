"""Contract for observation receipts consumed by a fresh reference backend."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from desktop_baton import with_baton
from desktop_handoff import Handoff, ReplayReference
from test_desktop_baton import Basic, jpeg, turn


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.model = m = ReplayReference.__new__(ReplayReference)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        m.directory, m.port = Path(tmp.name), 0
        self.received = []

        def post(endpoint, **data):
            self.assertEqual(endpoint, "prefill")
            img = data["img_path_prefix"]
            self.received.append(
                (data["cnt"], Path(img).read_bytes() if img else data["text"])
            )

        m.post = post

        def reset(live):
            m.round = 0
            m.reset_needed = False
            m.prefill(0)
            return live()

        m.reset = Mock(side_effect=reset)
        m.close = Mock()
        mock = patch("desktop_alternate.http.client.HTTPConnection")
        self.conn = mock.start()
        self.addCleanup(mock.stop)
        reply = self.conn.return_value.getresponse.return_value
        reply.status = 200
        reply.getheader.return_value = "text/event-stream"
        reply.__iter__.return_value = [
            b'data: {"content":"CLICK 2 2"}',
            b"data: [DONE]",
        ]

    def test_order_and_freshness(self):
        model = self.model
        q = turn(4, 3, ["WAIT", "CLICK 1 2"])
        for history in ((jpeg(1), jpeg(3)), (), (jpeg(3),)):
            self.received.clear()
            result = model.run(
                q, jpeg(4), lambda: True, lambda _: None, prior_views=history
            )
            self.assertEqual(result, {"reason": "stop", "text": "CLICK 2 2"})
            self.assertEqual(
                [n for n, _ in self.received], list(range(len(history) + 3))
            )
            self.assertEqual(
                [x for _, x in self.received[1:-1]],
                [bytes([i]) for i in [1, 3][2 - len(history) :]] + [bytes([4])],
            )
            self.assertIn(json.dumps(q["past"]), self.received[-1][1])
            self.assertTrue(model.reset_needed)
        self.assertEqual(model.reset.call_count, 3)
        self.assertEqual(model.close.call_count, 3)

    def test_handoff(self):
        port = {"compatible": Basic(), "reference": self.model}
        h = Handoff(
            with_baton(port, "compatible", "reference", 1, "anchor"),
            "compatible",
            "reference",
        )
        events = []
        for q in [turn(1), turn(2, 1, ["WAIT"])]:
            h.run(q, jpeg(q["id"]), lambda: True, events.append)
        self.assertEqual([x for _, x in self.received[1:-1]], [b"\x01", b"\x02"])
        self.assertEqual(events[-1]["baton"][0][:2], [1, 2])
        self.assertEqual(events[-1]["adapter"], "reference")

    def test_retract_during_import(self):
        out = self.model.run(
            turn(5),
            jpeg(5),
            lambda: len(self.received) < 2,
            self.fail,
            prior_views=(jpeg(2), jpeg(3)),
        )
        self.assertEqual("cancelled", out["reason"])
        self.assertEqual([i for i, _ in self.received], [0, 1])
        self.conn.assert_not_called()
        self.model.close.assert_called_once()

    def test_limits(self):
        for views in [(jpeg(1),) * 3, ("",), (1,), ("A" * (2**21 + 1),), []]:
            with self.assertRaises(ValueError):
                self.model.run(
                    turn(4), jpeg(4), lambda: True, self.fail, prior_views=views
                )
        self.model.reset.assert_not_called()
