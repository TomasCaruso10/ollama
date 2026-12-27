"""Late-binding controls independent of Ollama and X."""

import threading
import time
import unittest

import test_desktop_integration as transport
from desktop_bind import Bind
from desktop_input import TextInput
from desktop_node import Inbox


class JoinTest(unittest.TestCase):
    def test_media_prefix_and_second_order(self):
        prepared = []
        calls = []

        def prep(_, p):
            prepared.append(p)
            return {"tokens": 5}

        def decode(_, full, live, progress):
            self.assertTrue(live())
            self.assertNotIn("<|message_model|>", prepared[0]["Prompt"])
            self.assertTrue(full["Prompt"].startswith(prepared[0]["Prompt"]))
            self.assertEqual([x["data"] for x in full["Media"]], ["a", "b"])
            for m in full["Media"]:
                pos = m["tag_offsets"][0]
                self.assertTrue(full["Prompt"].encode()[pos:].startswith(b"[img-"))
            calls.append(1)
            return {"reason": "stop", "text": "KEY Tab"}

        model = Bind(0, lambda _: "¿Qué acción sigue?", prep, decode)
        out = model.bind({}, "a", lambda *_: "b", lambda: True, lambda *_: None)
        self.assertEqual(calls, [1])
        self.assertEqual(out["text"], "KEY Tab")

    def test_prepare_cancel(self):
        halt = threading.Event()

        def prefill(*a):
            halt.set()
            return {"tokens": 1}

        def forbidden(*_):
            self.fail("ran obsolete callback")

        model = Bind(0, lambda _: "abc", prefill, forbidden)
        out = model.bind({}, "a", forbidden, lambda: not halt.is_set(), forbidden)
        self.assertEqual(out["reason"], "cancelled")

    def test_early_token(self):
        model = Bind(0, lambda _: "abc", lambda *_: {"tokens": 10, "token": 7})
        with self.assertRaises(ValueError):
            model.bind({}, "a", None, lambda: True, None)

    def test_cancel_during_wait(self):
        started, ended = threading.Event(), threading.Event()

        class Peer:
            def send(self, event, **kw):
                if event == "result" and kw.get("reason") == "cancelled":
                    ended.set()

        class Waiting:
            def bind(self, q, jpeg, newer, live, progress):
                started.set()
                return {
                    "reason": "cancelled"
                    if newer(time.monotonic(), {}) is None
                    else "invalid",
                    "text": None,
                }

        service = Inbox(Peer(), Waiting())
        service.latest = (1, "a", "img", time.monotonic())
        service.thread.start()
        try:
            service.accept({"event": "ask", "id": 1, "idx": 1})
            self.assertTrue(started.wait(1))
            service.accept({"event": "cancel", "id": 1})
            self.assertTrue(ended.wait(1))
        finally:
            with service.cv:
                service.closed = True
                service.cv.notify_all()
            service.thread.join(1)
        self.assertFalse(service.thread.is_alive())

    def test_full_transport(self):
        edits = TextInput()
        edits.submit("commit", "A")

        def prefill(_, p):
            return {"tokens": 17}

        def decode(_, p, live, progress):
            progress({"cached": 17})
            return {"reason": "stop", "text": "DONE"}

        sender = Bind(0, lambda q: q["goal"], prefill, decode)
        report, lines = transport.MonitorTest().run_lab(sender, edits, lambda *a: True)
        self.assertEqual(report["bound"], 1)
        self.assertEqual(report["reused_prefills"], 1)
        self.assertEqual(report["used_frames"], 2)
        self.assertEqual(report["executed"], ["DONE"])
        self.assertGreater(
            next(k["idx"] for _, e, k in lines if e == "bound"),
            next(k["idx"] for _, e, k in lines if e == "ask"),
        )
