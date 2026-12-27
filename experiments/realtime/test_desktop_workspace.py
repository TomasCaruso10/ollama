"""Integration of the empty console, loopback wire and three nested applications.

No instructions or actions are injected. Only use with a disposable Xvfb.
"""

import contextlib
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from desktop_audit import verify
from desktop_node import Inbox
from desktop_wire import Wire


def quiet(root):
    with contextlib.ExitStack() as stack:
        child = stack.enter_context(
            subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    str(Path(__file__).with_name("desktop_run.py")),
                    str(root),
                    "127.0.0.1",
                    "127.0.0.1",
                    "800",
                    "48",
                    "--typing-watch",
                    "live",
                    "mesa",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )
        )

        def shutdown():
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(6)
                except subprocess.TimeoutExpired:
                    child.kill()

        stack.callback(shutdown)
        port = int(child.stdout.readline())
        with socket.create_connection(("127.0.0.1", port), timeout=15) as peer:
            wire = Wire(peer)
            wire.send("ready", backend="Loopback", mode="silent")
            inbox = Inbox(wire, object())
            n = 0
            end = time.monotonic() + 65
            for message in wire.events():
                if time.monotonic() > end:
                    raise TimeoutError("no guest closure")
                if message["event"] == "end":
                    wire.send("bye")
                    break
                if message["event"] not in ("reset", "frame"):
                    raise ValueError("unexpected activity before user commit")
                inbox.accept(message)
                if message["event"] == "frame":
                    n += 1
                    if n == 12:
                        print('{"kind":"stop","text":""}', file=child.stdin, flush=True)
        if child.wait(15):
            raise RuntimeError("incomplete guest shutdown")
        return verify(root / "live")


@unittest.skipUnless(
    os.environ.get("JARVIS_NESTED_DISPLAY") == "1", "isolated application suite"
)
class Silent(unittest.TestCase):
    def test_no_orders(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "anon"
            stats = quiet(root)
            self.assertEqual(stats["queries"], 0)
            self.assertEqual(stats["physical_events"], 0)
            self.assertGreaterEqual(stats["frames"], 12)
            for p in ("initial-view.png", "final-view.png"):
                self.assertTrue((root / "live" / p).is_file())
            self.assertEqual(
                (root / "live/home/Referencia.txt").read_bytes(), b"Borrador\n"
            )
