"""Faults are injected only in the test harness, never in the live engine."""

import json
import socket
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from audit import audit
from camera import run
from stress import replay


class StalledSender:
    def __init__(self, sock):
        self.sock = sock

    def makefile(self, *args):
        return self.sock.makefile(*args)

    def sendall(self, payload):
        if json.loads(payload).get("frame") == 6:
            time.sleep(3)
        self.sock.sendall(payload)


class TransportTest(unittest.TestCase):
    def test_three_second_stall(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "stall"
            sender, receiver = socket.socketpair()
            with ThreadPoolExecutor(max_workers=1) as pool, sender, path.open("x") as f:
                sender.settimeout(15)
                worker = pool.submit(replay, receiver, [0.92])
                run(StalledSender(sender), f, 10, 6, 160, 4, 1, 14)
                worker.result(timeout=10)
            result = audit(path)
            times = [
                row[0]
                for row in map(json.loads, path.read_text().splitlines())
                if row[1] == "frame"
            ]
            self.assertEqual(len(times), 60)
            self.assertGreater(result["peak_backlog"], 20)
            self.assertEqual(result["late"], result["cancelled"])
            self.assertGreater(result["cancelled"], 1)
            self.assertLess(max(t - i / 10 for i, t in enumerate(times)), 0.25)


if __name__ == "__main__":
    unittest.main()
