"""Latest-only visual encoding. The follower never chooses an action."""

import threading
import time

from worker import preview


class Follower:
    def __init__(self, port, encode=preview):
        self.port = port
        self.encode = encode
        self.cv = threading.Condition()
        self.pending = None
        self.busy = False
        self.closing = False
        self.rows = []
        self.inputs = self.replaced = 0
        self.last = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def observe(self, idx, sha, pixels):
        with self.cv:
            if self.closing:
                raise RuntimeError("closed")
            if self.last == sha:
                return
            self.last = sha
            self.inputs += 1
            if self.pending is not None:
                self.replaced += 1
            self.pending = (idx, sha, pixels, time.monotonic())
            self.cv.notify()

    def run(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.pending or self.closing)
                if not self.pending:
                    return
                self.busy = True
                idx, sha, data, received = self.pending
                self.pending = None
            t = time.monotonic()
            try:
                info = self.encode(self.port, data)
                row = {
                    "idx": idx,
                    "sha": sha,
                    "queue": t - received,
                    "start": t,
                    "end": time.monotonic(),
                    **info,
                }
            except (ValueError, OSError, RuntimeError, EOFError) as e:
                row = {"idx": idx, "sha": sha, "error": type(e).__name__}
            with self.cv:
                self.rows.append(row)
                self.busy = False
                self.cv.notify_all()

    def flush(self):
        with self.cv:
            if not self.cv.wait_for(
                lambda: not self.busy and not self.pending, timeout=25
            ):
                raise TimeoutError("encoder drain")
            result = {
                "changed": self.inputs,
                "superseded": self.replaced,
                "encodes": self.rows,
            }
            self.inputs = self.replaced = 0
            self.last = None
            self.rows = []
            return result

    def close(self):
        with self.cv:
            self.closing = True
            self.cv.notify_all()
        self.thread.join(25)
        if self.thread.is_alive():
            raise TimeoutError("encoder still active")
