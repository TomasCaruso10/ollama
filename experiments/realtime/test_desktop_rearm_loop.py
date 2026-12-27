"""Exercise the actual local dispatcher and event log, with no desktop access."""

import json
import queue
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

from desktop_audit import verify
from desktop_input import TextInput
from desktop_redraft_check import check_slots
from desktop_run import Lab


class Passive:
    """Answer frame receipts only. No proposal or action."""

    def __init__(self, channel):
        self.rx = queue.Queue()
        self.channel = channel
        self.keys = []
        self.reserved = {}
        self.lag = None
        self.retired = []
        self.seen = 0
        self.other = []

    def send(self, event, **p):
        if event == "reset":
            self.rx.put({"event": "reset_ack"})
        elif event == "frame":
            self.seen += 1
            self.rx.put({"event": "seen", "idx": p["idx"], "sha": p["sha"]})
            if self.lag is not None and self.seen >= self.lag:
                self.ack(self.keys[0])
                self.lag = None
        elif event == "reserve":
            self.keys.append(p["id"])
            self.reserved[p["id"]] = p["idx"]
            if len(self.keys) == 2 and self.retired != [self.keys[0]]:
                self.other.append("overlap")
        elif event == "withdraw":
            if len(self.keys) == 1:
                self.lag = self.seen + 7
            else:
                self.ack(p["id"])
        else:
            self.other.append(event)

    def ack(self, key):
        self.retired.append(key)
        self.rx.put({"event": "retired", "id": key, "idx": self.reserved[key]})

    def events(self):
        while (msg := self.rx.get()) is not None:
            yield msg


class Phases:
    def __init__(self, wire):
        self.wire = wire
        self.previous = 0
        self.extra = 0

    def image(self):
        size = len(self.wire.keys)
        if size != self.previous:
            self.previous = size
            self.extra = 0
            return Image.new("RGB", (160, 120), "navy")
        if self.wire.retired:
            self.extra += 1
            if self.extra >= 12:
                self.wire.channel.stop()
        return Image.new("RGB", (160, 120), "yellow")


class DraftDispatch(unittest.TestCase):
    def exercise(self, enabled):
        control = TextInput()
        wire = Passive(control)

        @contextmanager
        def temporary(folder, program, files):
            folder.mkdir()
            yield Phases(wire)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            lab = Lab(wire, base, 160, 4, source=temporary, watch=True)
            lab.reserve = True
            lab.renew_draft = enabled
            lab.follow = False
            lab.timeout = 6
            control.submit("draft", "unconfirmed")
            try:
                lab.trial("draft", "text", {}, "", channel=control)
            finally:
                lab.out.close()
                wire.rx.put(None)
                lab.recv.join(2)
            self.assertFalse(lab.recv.is_alive())
            self.assertFalse(wire.other)
            self.assertEqual(wire.retired, wire.keys)
            reviewed = verify(base / "draft")
            self.assertEqual(reviewed["physical_events"], 0)
            rows = list(
                map(json.loads, (base / "draft/events.jsonl").read_text().splitlines())
            )
            self.assertEqual(rows[-1][-1]["reason"], "stopped")
            previews = [p for t, k, p in rows if k == "reserve"]
            self.assertEqual(len({p["sha"] for p in previews}), 1)
            self.assertEqual(len({p["id"] for p in previews}), len(previews))
            return check_slots(rows, enabled)

    def test_default_does_not_retry(self):
        self.assertEqual(self.exercise(False), (1, 1, 0))

    def test_one_new_ticket_after_retirement_and_settle(self):
        self.assertEqual(self.exercise(True), (2, 2, 0))
