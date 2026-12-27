"""Test the actual relay multiplexor with loopback TCP and delayed transport.
No inference, X server or action interface involved.
"""

import contextlib
import hashlib
import queue
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor

from desktop_relay import Relay
from desktop_wire import FrameCodec, Wire
from test_desktop_relay import Side


class NullWriter:
    def send(self, last):
        if last != b"0\r\n\r\n":
            raise ValueError("missing EOF")


class Loop:
    def __init__(self):
        self.events = queue.Queue()
        self.closed = False
        self.active = 0
        self.nacks = set()
        self.conn = NullWriter()

    def close(self, abort):
        self.closed = True

    def receive(self):
        return self.events.get(timeout=6)

    def send(self, op, **kw):
        if op == "observe":
            self.events.put(
                {
                    "event": "observed",
                    "frame": kw["frame"],
                    "sha256": kw["payload"]["sha256"],
                }
            )
        elif op == "next":
            self.events.put({"event": "accepted", "id": kw["id"], "frame": kw["frame"]})
            self.events.put(
                {
                    "event": "result",
                    "id": kw["id"],
                    "frame": kw["frame"],
                    "body": {
                        "step": 0,
                        "finish": "eos",
                        "eos": True,
                        "message": "DONE",
                    },
                }
            )
        elif op == "end":
            self.events.put({"event": "bye"})
        else:
            raise ValueError(op)


class Bus(unittest.TestCase):
    def test_provider_while_outstanding(self):
        with contextlib.ExitStack() as stack:
            listener = stack.enter_context(socket.socket())
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            local = Wire(
                stack.enter_context(socket.create_connection(listener.getsockname()))
            )
            other = Wire(stack.enter_context(listener.accept()[0]))
            local.sock.settimeout(7)
            other.sock.settimeout(7)
            link = Loop()
            remote = Side()
            remote.gate.clear()
            adapter = Relay(other, link, {"chat": remote}, ["chat", "mlx"])
            pool = stack.enter_context(ThreadPoolExecutor(1))
            sender = pool.submit(adapter.serve)
            stack.callback(remote.gate.set)
            recv = local.events()
            stack.callback(recv.close)
            codec = FrameCodec()

            def issue(i):
                b = f"sample {i}".encode()
                sha = hashlib.sha256(b).hexdigest()
                local.send("frame", idx=i, sha=sha, **codec.pack(b))
                self.assertEqual(next(recv), {"event": "seen", "idx": i, "sha": sha})
                local.send(
                    "ask",
                    id=i,
                    idx=i,
                    seq=i,
                    goal=f"goal {i}",
                    past=[],
                    size=[800, 600],
                )
                x = next(recv)
                self.assertEqual((x["event"], x["id"]), ("first", i))

            issue(1)
            local.send("cancel", id=1)
            self.assertEqual(next(recv), {"event": "cancel_ack", "id": 1})
            issue(2)
            first = next(recv)
            self.assertEqual(
                [first["id"], first["reason"], first["text"]], [2, "stop", "DONE"]
            )
            self.assertEqual("mlx", first["steps"][0]["provider"])
            self.assertFalse(remote.gate.is_set())
            remote.gate.set()
            late = next(recv)
            self.assertEqual(
                [late["id"], late["reason"], late["text"]], [1, "cancelled", None]
            )
            self.assertNotIn("WRONG", str(late))
            local.send("drain")
            self.assertEqual(next(recv)["engine"]["acks"], 2)
            local.send("end")
            self.assertEqual(next(recv), {"event": "bye"})
            sender.result(timeout=10)
            self.assertTrue(link.closed)
            self.assertFalse(adapter.wire.reader.is_alive())
