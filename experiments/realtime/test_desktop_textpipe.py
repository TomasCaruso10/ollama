"""Real pipes & loopback. No inference, model scores or task-solving actions."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from desktop_interleave import analyze
from desktop_node import Inbox
from desktop_wire import Wire


class ProtocolOnly:
    def __init__(self):
        self.seen = []
        self.cancelled = False

    def run(self, q, jpeg, live, progress):
        self.seen.append((q["id"], q["seq"]))
        progress({"delta": 1})
        if len(self.seen) == 1:
            t = time.monotonic()
            while live() and time.monotonic() - t < 2:
                time.sleep(0.02)
            self.cancelled = not live()
            return {"reason": "cancelled", "text": None}
        return {"reason": "stop", "text": "DONE"}


@unittest.skipUnless(os.environ.get("JARVIS_NESTED_DISPLAY") == "1", "isolated desktop")
class TextPipe(unittest.TestCase):
    def trial(self, mode):
        model = ProtocolOnly()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "incoming"
            with subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    str(Path(__file__).with_name("desktop_interleave.py")),
                    str(path),
                    "127.0.0.1",
                    "127.0.0.1",
                    "token",
                    mode,
                ],
                stdout=subprocess.PIPE,
                encoding="utf8",
            ) as child:
                try:
                    port = int(child.stdout.readline())
                    with socket.create_connection(("127.0.0.1", port)) as peer:
                        stream = Wire(peer)
                        stream.send("ready", backend="test", mode="chat", binary="mock")
                        Inbox(stream, model).serve()
                    child.communicate(timeout=15)
                    self.assertEqual(0, child.returncode)
                finally:
                    if child.poll() is None:
                        child.terminate()
            summary = analyze(path)
            self.assertTrue(model.cancelled)
            self.assertTrue(summary["exercised"])
            self.assertGreaterEqual(summary["to_revision_ms"], 0)
            self.assertGreaterEqual(summary["to_ack_ms"], 0)
            self.assertGreaterEqual(summary["to_discard_ms"], 0)
            self.assertIsNone(summary["to_key_stop_ms"])
            self.assertGreaterEqual(summary["commit_to_new_query_ms"], 0)
            self.assertFalse(summary["saved"])
            self.assertEqual(2, len(model.seen))
            self.assertGreater(model.seen[1][1], model.seen[0][1])
            rows = [
                p
                for _, e, p in map(
                    json.loads,
                    (path / "live" / "events.jsonl").read_text().splitlines(),
                )
                if e == "input"
            ]
            self.assertEqual(2, sum(r["kind"] == "commit" for r in rows))

    def test_messages(self):
        self.trial("messages")

    def test_direct(self):
        self.trial("direct")
