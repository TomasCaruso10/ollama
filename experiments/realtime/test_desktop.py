import base64
import hashlib
import json
import threading
import unittest
import zlib

from desktop_actions import Action, parse
from desktop_node import Inbox
from desktop_policy import build
from desktop_stream import read_steps
from desktop_wire import FrameCodec, Outbox


def digest(data):
    return hashlib.sha256(data).hexdigest()


def row(step, message="K", finish="", eos=False):
    return json.dumps({"step": step, "message": message, "finish": finish, "eos": eos})


class Events:
    def __init__(self):
        self.log = []
        self.cv = threading.Condition()

    def send(self, kind, **fields):
        with self.cv:
            self.log.append((kind, fields))
            self.cv.notify_all()

    def results(self):
        return [p for k, p in self.log if k == "result"]


class DesktopTest(unittest.TestCase):
    def test_mouse_keys_are_literal(self):
        for i in range(1, 13):
            self.assertEqual(parse(f"F{i}", (80, 60)), Action("KEY", (f"F{i}",)))
        self.assertEqual(parse("CTRL+A", (80, 60)), Action("KEY", ("Control_L", "a")))
        self.assertEqual(
            parse("KEY shift+ctrl+n", (80, 60)),
            Action("KEY", ("Shift_L", "Control_L", "n")),
        )
        self.assertEqual(parse("CLICK 12 34\n", (80, 60)), Action("CLICK", (12, 34)))
        self.assertEqual(
            parse("TYPE  Hello ! ", (80, 60)), Action("TYPE", (" Hello ! ",))
        )
        self.assertEqual(
            parse("DRAG 79 59 0 0", (80, 60)), Action("DRAG", (79, 59, 0, 0))
        )

    def test_unsupported(self):
        for invalid in [
            "KEY Ctrl+a\nTYPE x",
            "F13",
            "KEY F0",
            "RIGHT 0 60",
            "KEY Control_L",
            "CLICK 80 0",
            "CLICK -1 0",
            "CLICK 12,34",
            "TYPE a\t",
            "KEY CTRL+CTRL+A",
            "CLICK 12 34;",
            "RUN foo",
            "DONE extra",
            "",
            False,
            None,
            [],
        ]:
            with self.subTest(raw=invalid), self.assertRaises(ValueError):
                parse(invalid, (80, 60))
        for raw in ["CTRL+A", "KEY q", "TYPE x"]:
            with self.assertRaises(ValueError):
                parse(raw, (80, 60), True)

    def test_changed_frame(self):
        enc, dec = FrameCodec(), FrameCodec()
        last = None
        for raw in [
            b"*" * 2800,
            b"*" * 1299 + b"!" + b"*" * 1500,
            b"*" * 1299 + b"!" + b"*" * 1500,
            b"x",
            b"x",
            bytes(range(256)),
            b"Z" * 90000,
        ]:
            packet = enc.pack(raw)
            self.assertEqual(not packet, last == raw)
            self.assertEqual(dec.unpack(dict(packet, sha=digest(raw))), raw)
            last = raw

    def test_corrupt_frame(self):
        codec = FrameCodec()
        a = b"test"
        for invalid in [
            {"sha": digest(a)},
            {"sha": "wrong", "jpeg": base64.b64encode(a).decode()},
            {"sha": digest(a), "z": "no", "h": 1, "t": 1},
            {
                "sha": digest(a),
                "z": base64.b64encode(zlib.compress(a) + b"junk"),
                "h": 0,
                "t": 0,
            },
        ]:
            with self.assertRaises(ValueError):
                codec.unpack(invalid)
            self.assertIsNone(codec.last)

    def test_partial_stream(self):
        for seq in [
            [],
            [row(0)],
            [row(1)],
            [row(0), row(0)],
            [row(0, finish="stop")],
            [row(0, finish="weird")],
        ]:
            with self.assertRaises((ValueError, EOFError)):
                read_steps(seq, lambda: True, lambda x: None, 8)
        self.assertEqual(
            read_steps(
                [row(0, "CLICK 30 10", "length")], lambda: True, lambda x: None, 1
            ),
            {"reason": "length", "text": None},
        )

    def test_cancellation_at_boundary(self):
        for j in (1, 2):
            calls = []
            result = read_steps(
                [row(0), row(1, "KEY A<|end_message|>", "stop")],
                lambda j=j, calls=calls: len(calls) < j,
                calls.append,
                2,
            )
            self.assertEqual(result, {"reason": "cancelled", "text": None})

    def test_line_protocol(self):
        def output(data):
            return read_steps(
                [row(0, data, "stop")], lambda: True, lambda _: None, 3, True
            )

        for value in ("KEY Tab", "TYPE  A  ", "WRONG"):
            self.assertEqual(output(value + "\n")["text"], value)
            self.assertEqual(output(value + "<|end_message|>\n")["text"], value)
            self.assertEqual(output(value + "\nKEY q")["text"], value)
        with self.assertRaises(ValueError):
            output("KEY Enter")

    def test_exact_result(self):
        for text in ["wrong", "CLICK 45 400", "TYPE Hello there  ", "CLICK 9 9\nKEY q"]:
            self.assertEqual(
                read_steps(
                    [row(0, text + "<|end_message|>", "stop")],
                    lambda: True,
                    lambda x: None,
                    1,
                )["text"],
                text,
            )
        self.assertEqual(
            read_steps([row(0, "DONE", "eos", True)], lambda: True, lambda x: None, 1)[
                "text"
            ],
            "DONE",
        )

    def test_strict_offsets(self):
        q = {"size": [640, 480], "goal": "Cambiá «ñandú»", "past": ["TYPE [img-0]"]}
        for layout in ["early", "late"]:
            payload = build(layout, q, "data")
            offset = payload["Media"][0]["tag_offsets"][0]
            self.assertTrue(
                payload["Prompt"]
                .encode()[offset:]
                .startswith(b"[img-0]<|end_message|>")
            )
            self.assertIn(q["goal"], payload["Prompt"])

    def test_perception_during_generation(self):
        gate = threading.Event()
        started = threading.Event()

        class Slow:
            def run(self, q, jpeg, live, progress):
                if q["id"] == 1:
                    started.set()
                    if not gate.wait(3):
                        raise TimeoutError("latch")
                    return {
                        "reason": "cancelled" if not live() else "stop",
                        "text": None,
                    }
                return {"reason": "stop", "text": base64.b64decode(jpeg).decode()}

        events = Events()
        inbox = Inbox(events, Slow())
        inbox.thread.start()
        try:
            for i in range(1, 4):
                v = str(i).encode()
                inbox.accept(
                    {
                        "event": "frame",
                        "idx": i,
                        "sha": digest(v),
                        "jpeg": base64.b64encode(v).decode(),
                    }
                )
                if i == 1:
                    inbox.accept({"event": "ask", "id": 1, "idx": 1})
                    self.assertTrue(started.wait(3))
                if i == 1:
                    inbox.accept({"event": "cancel", "id": i})
                if i == 2:
                    inbox.accept({"event": "ask", "id": 2, "idx": 2})
                    inbox.accept({"event": "cancel", "id": 2})
            inbox.accept({"event": "ask", "id": 3, "idx": 3})
            gate.set()
            with events.cv:
                self.assertTrue(
                    events.cv.wait_for(lambda: len(events.results()) == 3, timeout=3)
                )
            self.assertEqual(
                {r["id"]: r["reason"] for r in events.results()},
                {1: "cancelled", 2: "cancelled", 3: "stop"},
            )
            self.assertEqual(events.results()[-1]["text"], "3")
        finally:
            gate.set()
            with inbox.cv:
                inbox.closed = True
                inbox.cv.notify()
            inbox.thread.join(3)

    def test_blocked_send(self):
        started, gate = threading.Event(), threading.Event()

        class Delayed(Events):
            def send(self, kind, **fields):
                started.set()
                if not gate.wait(3):
                    raise TimeoutError("timeout")
                super().send(kind, **fields)

        target = Delayed()
        out = Outbox(target)
        out.send("frame", idx=0)
        self.assertTrue(started.wait(1))
        for j in range(1, 33):
            out.send("frame", idx=j)
        self.assertFalse(target.log)
        gate.set()
        out.close()
        self.assertEqual([x["idx"] for _, x in target.log], list(range(33)))


class RevisionTest(unittest.TestCase):
    def test_permit_revoked_between_check_and_press(self):
        from desktop_input import Permit, TextInput

        stream = TextInput()
        start = stream.submit("commit", "goal")
        permit = Permit(stream, start.seq, lambda: True)
        received = []
        self.assertTrue(permit())
        self.assertTrue(permit.emit(lambda: received.append("old")))
        # A new draft arrives after a positive current() check.
        self.assertTrue(permit())
        stream.submit("draft", "g")
        self.assertFalse(permit.emit(lambda: received.append("too late")))
        next_order = stream.submit("commit", "goal")
        self.assertFalse(permit.emit(lambda: received.append("same text")))
        offline = Permit(stream, next_order.seq, lambda: False)
        self.assertFalse(offline.emit(lambda: received.append("offline")))
        self.assertEqual(received, ["old"])

    def test_stale_and_aba(self):
        from desktop_input import TextInput

        r = TextInput()
        one = r.submit("commit", "A")
        self.assertTrue(r.current(one.seq))
        r.submit("draft", "AB")
        self.assertFalse(r.current(one.seq))
        three = r.submit("commit", "A")
        self.assertTrue(r.current(three.seq))
        self.assertFalse(r.current(one.seq))
        self.assertEqual([u.seq for u in r.changes()], [1, 2, 3])
        r.submit("stop")
        self.assertFalse(r.current(three.seq))
        with self.assertRaises(RuntimeError):
            r.submit("commit", "B")

    def test_draft_cannot_authorize_actions(self):
        from desktop_input import TextInput

        r = TextInput()
        seq = r.submit("draft", "a").seq
        self.assertFalse(r.current(seq))
        with self.assertRaises(ValueError):
            r.submit("commit", "    ")
        with self.assertRaises(ValueError):
            r.submit("key", "Enter")
        with self.assertRaises(ValueError):
            r.read(['{"kind":"commit","text":"A","run":"b"}'])
        self.assertEqual(r.changes()[-1].kind, "stop")

    def test_fails_closed(self):
        from desktop_input import TextInput

        r = TextInput()
        r.read(['{"kind":"commit","text":"A"}'])
        self.assertFalse(r.current(1))
        self.assertEqual([v.kind for v in r.changes()], ["commit", "stop"])

    def test_release_on_interrupt(self):
        from unittest.mock import Mock, patch

        from Xlib import X
        from Xlib.ext import xtest

        from desktop_actions import perform

        d = Mock()
        d.keysym_to_keycode.side_effect = lambda x: x
        d.keycode_to_keysym.side_effect = lambda x, _: x
        events = []

        def push(d, kind, detail, **kw):
            events.append((kind, detail))

        with patch.object(xtest, "fake_input", push):
            self.assertFalse(
                perform(Mock(d=d), Action("TYPE", ("abcdef",)), lambda: len(events) < 2)
            )
            self.assertEqual(events, [(X.KeyPress, 97), (X.KeyRelease, 97)])
            events.clear()
            self.assertFalse(
                perform(
                    Mock(d=d), Action("DRAG", (8, 9, 45, 63)), lambda: len(events) < 4
                )
            )
            self.assertEqual(events[-1], (X.ButtonRelease, 1))


class ChatTest(unittest.TestCase):
    def test_exact_and_missing(self):
        from desktop_chat import read_output

        report = []

        def finish(txt):
            return read_output(
                [
                    json.dumps(
                        {
                            "message": {"content": txt},
                            "done": True,
                            "done_reason": "stop",
                        }
                    )
                ],
                lambda: True,
                report.append,
            )

        self.assertEqual(finish('{"action":"KEY Shift+A"}')["text"], "KEY Shift+A")
        self.assertEqual(finish('{"action":"bad","other":"ok"}')["reason"], "invalid")
        self.assertEqual(finish('{"action":"TYPE"}')["text"], "TYPE")
        self.assertEqual(finish("{bad}")["reason"], "invalid")
        with self.assertRaises(EOFError):
            read_output([], lambda: True, report.append)

    def test_cancelled(self):
        from desktop_chat import read_output

        self.assertEqual(
            read_output(["not json"], lambda: False, [].append)["reason"], "cancelled"
        )


class PreviewTest(unittest.TestCase):
    def test_latest_only(self):
        from desktop_preview import Follower

        started, gate = threading.Event(), threading.Event()

        def encoder(port, data):
            started.set()
            if not gate.wait(3):
                raise TimeoutError("latch")
            return {"cached": True}

        f = Follower(1000, encoder)
        try:
            f.observe(1, "a", b"a")
            self.assertTrue(started.wait(2))
            for i in range(2, 102):
                f.observe(i, str(i), str(i).encode())
            f.observe(102, "101", b"101")
            gate.set()
            trace = f.flush()
            self.assertEqual([r["idx"] for r in trace["encodes"]], [1, 101])
            self.assertEqual(trace["changed"], 101)
            self.assertEqual(trace["superseded"], 99)
            self.assertFalse(f.flush()["encodes"])
        finally:
            gate.set()
            f.close()
