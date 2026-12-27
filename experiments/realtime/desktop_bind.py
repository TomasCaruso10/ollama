"""Late binding over an exact, ordered visual prefix. No GUI knowledge."""

import http.client
import time

from desktop_stream import stream
from incremental import eval_request, incremental


class Bind:
    """Prepare, join a fresh observation, then decode. Never sample between views."""

    def __init__(self, port, question, prepare=eval_request, decode=stream):
        self.port = port
        self.question = question
        self.prepare = prepare
        self.decode = decode

    def bind(self, q, jpeg, newer, live, progress):
        cancelled = {"text": None, "reason": "cancelled"}
        if not live():
            return cancelled
        text = (
            "Two consecutive views of the same screen follow. "
            "Act on the LAST one.\n" + self.question(q)
        )
        prefix = incremental([jpeg], text, True)
        stats = self.prepare(self.port, prefix)
        prepared = time.monotonic()
        if {"token", "text", "message"}.intersection(stats) or not stats.get("tokens"):
            raise ValueError("invalid visual prefill")
        if not live():
            return cancelled
        latest = newer(prepared, stats)
        if not live() or latest is None:
            return cancelled
        full = incremental([jpeg, latest], text)
        if (
            not full["Prompt"].startswith(prefix["Prompt"])
            or full["Media"][:1] != prefix["Media"]
        ):
            raise ValueError("prefix drift")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            return self.decode(conn, full, live, progress)
        finally:
            conn.close()
