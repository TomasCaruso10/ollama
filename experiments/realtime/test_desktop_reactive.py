import hashlib
import unittest

from desktop_reactive import Bridge, turn_payload
from desktop_wire import FrameCodec


class Port:
    def __init__(self):
        self.messages = []
        self.active = 0

    def send(self, event, **data):
        self.messages.append(dict(event=event, **data))

    def interrupt(self):
        self.send("cancel", id=self.active)


class RevisionTest(unittest.TestCase):
    def test_more_work_changes_only_the_limit(self):
        q = {"goal": "Una ficha", "size": [800, 600], "past": ["WAIT"]}
        normal = turn_payload(q, "minimal", contract="device")
        self.assertNotIn("headroom", normal)
        self.assertEqual(
            turn_payload(q, "minimal", contract="device", headroom=384),
            normal | {"headroom": 384},
        )
        for bad in (True, -1, 0.1, 385, "384"):
            self.assertRaises(ValueError, turn_payload, q, "minimal", headroom=bad)
        for effort, cap in (("none", 0), ("low", 256)):
            self.assertRaises(
                ValueError, turn_payload, q, effort, allowance=cap, headroom=1
            )
        self.assertRaises(ValueError, Bridge, self.screen, self.mlx, None, headroom=12)

    def long_job(self):
        self.bridge = Bridge(
            self.screen, self.mlx, None, effort="minimal", headroom=384
        )
        self.frame(1)
        self.ask(1)
        self.event("accepted", 1)
        for i in range(39):
            self.event("step", 1, step=i, finish="", eos=False)
        self.assertEqual(self.outputs(), [])

    def test_bounded_continuation(self):
        self.long_job()
        self.event(
            "result",
            1,
            step=39,
            finish="eos",
            eos=True,
            message="BAD CHOICE",
            eval_count=896,
            headroom=384,
        )
        self.assertEqual(self.outputs(), [(1, "stop", "BAD CHOICE")])

    def test_bounded_no_fabrication(self):
        self.long_job()
        self.event(
            "result",
            1,
            step=39,
            finish="length",
            eos=False,
            eval_count=896,
            headroom=384,
        )
        self.assertEqual(self.outputs(), [(1, "length", None)])

    def test_bounded_receipt(self):
        self.long_job()
        for details in (
            {},
            {"headroom": 384},
            {"headroom": 0, "eval_count": 89},
            {"headroom": 384, "eval_count": 897},
        ):
            with self.assertRaisesRegex(ValueError, "headroom"):
                self.event(
                    "result",
                    1,
                    step=39,
                    finish="eos",
                    eos=True,
                    message="TYPE 12",
                    **details,
                )
        self.assertEqual(self.outputs(), [])

    def test_bounded_revoke(self):
        self.long_job()
        self.bridge.desktop({"event": "cancel", "id": 1})
        self.event(
            "result",
            1,
            step=39,
            finish="eos",
            eos=True,
            message="TYPE 12",
            eval_count=896,
            headroom=384,
        )
        self.assertEqual(self.outputs(), [(1, "cancelled", None)])

    def test_keyboard_routing_is_an_observation_not_an_action(self):
        from desktop_reserve import identical

        plain = {"goal": "Un cambio", "size": [800, 600], "past": ["WAIT"]}
        self.assertFalse(identical(plain, plain | {"focus": "pointer"}))
        self.assertTrue(identical(plain, plain.copy()))
        p = turn_payload(plain, "minimal")
        f = turn_payload(plain | {"focus": "pointer"}, "minimal")
        self.assertEqual(p | {"system": f["system"]}, f)
        self.assertTrue(f["system"].startswith(p["system"]))
        self.assertIn("MOVE", f["system"][len(p["system"]) :])
        self.assertEqual(p, turn_payload(plain, "minimal"))
        with self.assertRaises(ValueError):
            turn_payload(plain | {"focus": "invented"}, "minimal")

    def test_interrupted_history_only_once(self):
        from desktop_chat import packet, tool_packet
        from desktop_compatible import compatible_request
        from desktop_node import question

        q = {
            "goal": "Otro",
            "size": [800, 600],
            "past": ["KEY CTRL+A"],
            "partial": [{"after": 1, "sent": "Cortado", "op": "TYPE", "events": 7}],
        }
        payload = packet(q, "image", "minimal")["messages"][1]["content"]
        self.assertEqual(turn_payload(q, "minimal")["text"], payload)
        compat = compatible_request(q, "image", "local")
        self.assertEqual(compat["messages"][1]["content"][1]["text"], payload)
        for line in (
            payload,
            question(q),
            tool_packet(q, "image")["messages"][-1]["content"],
        ):
            self.assertEqual(1, line.count("Cortado"))

    def test_native_chat_equivalence(self):
        from desktop_chat import packet

        q = {
            "id": 1,
            "goal": "Usá la ventana [img-0]",
            "size": [800, 600],
            "past": ["CLICK 86 225"],
        }
        native = turn_payload(q, "low")
        before = packet(q, "jpeg", "low")
        self.assertEqual(native["system"], before["messages"][0]["content"])
        self.assertEqual(native["text"], before["messages"][1]["content"])
        self.assertNotIn("images", native)
        self.assertIn(
            "Cortado",
            turn_payload(dict(q, partial=[{"sent": "Cortado"}]), "minimal")["text"],
        )
        with self.assertRaises(ValueError):
            turn_payload(q, "remote")

    def setUp(self):
        self.screen = Port()
        self.mlx = Port()
        self.bridge = Bridge(self.screen, self.mlx, lambda q: q["goal"])
        self.codec = FrameCodec()

    def frame(self, number):
        data = b"test" + str(number).encode()
        digest = hashlib.sha256(data).hexdigest()
        self.bridge.desktop(
            dict(event="frame", idx=number, sha=digest, **self.codec.pack(data))
        )
        self.bridge.event({"event": "observed", "frame": number, "sha256": digest})

    def ask(self, key, **args):
        action = {
            "event": "ask",
            "id": key,
            "idx": key,
            "seq": 1,
            "goal": "red",
            "past": [],
            "partial": [],
            "size": [800, 600],
        }
        self.bridge.desktop({**action, **args})

    def event(self, name, key, **body):
        self.bridge.event({"event": name, "id": key, "frame": key, "body": body})

    def start(self):
        self.frame(1)
        self.ask(1)
        self.event("accepted", 1)
        self.event("step", 1, step=0, finish="", token=67, eos=False, message="TYPE")

    def result(self, key, text, n=0):
        self.event(
            "result",
            key,
            step=n,
            finish="stop",
            token=33,
            eos=False,
            message=text + "\n",
        )

    def outputs(self):
        return [
            (i["id"], i["reason"], i["text"])
            for i in self.screen.messages
            if i["event"] == "result"
        ]

    def test_replacement(self):
        self.start()
        self.frame(2)
        self.ask(2, parent=1)
        self.assertEqual(
            self.mlx.messages[-1], {"event": "revise", "id": 2, "frame": 2, "parent": 1}
        )
        self.event("discard", 1)
        self.event("accepted", 2)
        self.result(2, "TYPE xyz")
        self.assertEqual(
            self.outputs(), [(1, "cancelled", None), (2, "stop", "TYPE xyz")]
        )
        self.bridge.desktop({"event": "drain"})
        self.assertEqual(self.screen.messages[-1]["engine"]["during"], [[1, 2]])

    def test_race(self):
        self.start()
        self.frame(2)
        self.ask(2, parent=1)
        self.result(1, "TYPE old", 1)
        self.event("conflict", 2)
        self.assertEqual(
            self.outputs(), [(1, "cancelled", None), (2, "conflict", None)]
        )
        self.frame(3)
        self.ask(3)
        self.event("accepted", 3)
        self.result(3, "KEY Ctrl+A")
        self.assertEqual(self.outputs()[-1], (3, "stop", "KEY Ctrl+A"))

    def test_parent_closed(self):
        self.start()
        self.result(1, "WAIT", 1)
        self.frame(2)
        self.ask(2, parent=1)
        self.assertEqual(self.mlx.messages[-1]["event"], "next")
        self.assertEqual(self.bridge.jobs[2].route, "fresh")

    def test_separate_goals(self):
        self.start()
        self.frame(2)
        for op in [
            {"goal": "blue"},
            {"seq": 2},
            {"past": ["KEY x"]},
            {"partial": [{"after": 0}]},
        ]:
            with self.assertRaises(ValueError):
                self.ask(2, parent=1, **op)
        with self.assertRaises(ValueError):
            self.ask(2)
        self.bridge.desktop({"event": "cancel", "id": 1})
        self.assertEqual(self.mlx.messages[-1], {"event": "cancel", "id": 1})
        self.ask(2, goal="blue", seq=2)
        self.assertEqual(self.mlx.messages[-1]["event"], "next")
        self.assertNotIn("red", self.mlx.messages[-1]["payload"]["Prompt"])
        self.event("discard", 1)
        self.event("accepted", 2)
        self.result(2, "TYPE blue")
        self.assertEqual(self.outputs()[-1], (2, "stop", "TYPE blue"))

    def test_cannot_rewrite_or_publish_without_receipt(self):
        self.frame(1)
        self.ask(1)
        with self.assertRaises(ValueError):
            self.result(1, "TYPE x")
        self.event("accepted", 1)
        with self.assertRaises(ValueError):
            self.result(1, "TYPE x", 1)
        with self.assertRaises(ValueError):
            self.bridge.desktop({"event": "drain"})
        with self.assertRaises(ValueError):
            self.bridge.event({"event": "observed", "frame": 1, "sha256": ""})
        with self.assertRaises(ValueError):
            self.bridge.event({"event": "step", "frame": 2, "id": 1})
        self.assertFalse(self.outputs())

    def test_transition_tracks_only_revisions(self):
        self.bridge = Bridge(self.screen, self.mlx, None, effort="minimal", changes=2)
        for n in range(1, 6):
            self.frame(n)
            if n == 1:
                self.ask(n)
                self.assertEqual(self.mlx.messages[-1]["payload"]["changes"], 2)
            else:
                self.ask(n, parent=n - 1)
                self.event("discard", n - 1)
            self.event("accepted", n)
        self.event(
            "result", 5, step=0, eos=True, finish="eos", message="WAIT", changes=[3, 4]
        )
        self.frame(6)
        self.ask(6, seq=2, goal="Another task")
        self.event("accepted", 6)
        self.event(
            "result", 6, step=0, eos=True, finish="eos", message="DONE", changes=[]
        )
        self.assertEqual(
            [r.get("text") for r in self.screen.messages if r.get("reason") == "stop"],
            ["WAIT", "DONE"],
        )

    def test_transition_uses_received_input_only(self):
        self.bridge = Bridge(
            self.screen, self.mlx, None, effort="low", changes=2, depth=1
        )
        for n in (1, 2):
            self.frame(n)
            self.ask(n, **({"parent": n - 1} if n > 1 else {}))
            if n > 1:
                self.event("discard", n - 1)
            self.event("accepted", n)
        self.event(
            "result",
            2,
            step=0,
            eos=True,
            finish="eos",
            message="WAIT",
            changes=[1],
            memory=[],
        )
        self.frame(3)
        self.ask(3, past=["WAIT"])
        self.event("accepted", 3)
        self.event(
            "result",
            3,
            step=0,
            eos=True,
            finish="eos",
            message="DONE",
            changes=[],
            earlier=[1],
            memory=[[2, 2]],
        )
        self.frame(4)
        self.ask(4, seq=2, goal="new")
        self.event("accepted", 4)
        with self.assertRaisesRegex(ValueError, "preceding revisions"):
            self.event(
                "result",
                4,
                step=0,
                eos=True,
                finish="eos",
                message="DONE",
                changes=[],
                earlier=[1],
                memory=[],
            )

    def _withdraw(self, timing, rewind=False):
        self.mlx.can_rewind = rewind
        self.bridge = Bridge(
            self.screen, self.mlx, None, effort="minimal", depth=2, anchor=True
        )
        self.frame(1)
        self.ask(1)
        self.event("accepted", 1)
        self.event(
            "result", 1, step=0, eos=True, finish="eos", message="DONE", memory=[]
        )
        self.frame(2)
        self.ask(2, past=["DONE"], receipt=1)
        self.assertEqual(self.mlx.messages[-1]["payload"]["after"], 1)
        self.event("accepted", 2)
        cancel = {"event": "cancel", "id": 2}
        if timing != "offered":
            self.bridge.desktop(cancel)
        if timing == "running":
            self.event("discard", 2)
        else:
            self.event(
                "result",
                2,
                step=0,
                eos=True,
                finish="eos",
                message="CLICK 400 150",
                memory=[[1, 1]],
            )
        self.bridge.desktop(cancel)
        self.bridge.desktop(cancel)
        self.assertEqual(self.mlx.messages.count(cancel), 1)
        self.frame(3)
        self.ask(3, past=["DONE"], receipt=1)
        q = self.mlx.messages[-1]["payload"]
        self.assertEqual(q["after"], 1 if rewind else 0)
        self.assertIn("DONE", q["text"])
        self.assertNotIn("CLICK 400 150", q["text"])
        self.event("accepted", 3)
        self.event(
            "result",
            3,
            step=0,
            eos=True,
            finish="eos",
            message="WAIT",
            memory=[[1, 1]] if rewind else [],
        )
        self.bridge.desktop(cancel)
        self.frame(4)
        self.ask(4, past=["DONE", "WAIT"], receipt=3)
        self.assertEqual(self.mlx.messages[-1]["payload"]["after"], 3)
        self.assertEqual(self.mlx.messages.count(cancel), 1)
        self.assertEqual(self.outputs()[-1], (3, "stop", "WAIT"))

    def test_cancel_while_computing(self):
        self._withdraw("running")

    def test_cancel_in_return_in_flight(self):
        self._withdraw("crossed")

    def test_cancel_while_rechecking_pixels(self):
        self._withdraw("offered")

    def test_rewind_offered(self):
        self._withdraw("offered", True)

    def test_rewind_in_flight(self):
        self._withdraw("crossed", True)

    def test_rewind_running(self):
        self._withdraw("running", True)

    def test_no_history_after_exhausted_completion(self):
        self.bridge = Bridge(
            self.screen, self.mlx, None, effort="minimal", depth=2, anchor=True
        )
        for k in (1, 2):
            self.frame(k)
            self.ask(k, past=[] if k == 1 else ["WAIT"])
            self.event("accepted", k)
            if k == 1:
                self.event(
                    "result",
                    k,
                    step=0,
                    eos=True,
                    finish="eos",
                    message="WAIT",
                    memory=[],
                )
            else:
                self.event(
                    "result", k, step=0, eos=False, finish="length", memory=[[1, 1]]
                )
        self.assertEqual(self.outputs()[-1], (2, "length", None))
        self.frame(3)
        self.ask(3, past=["WAIT"])
        self.assertEqual(self.mlx.messages[-1]["payload"]["after"], 0)

    def test_worker_status_does_not_require_body_or_frame(self):
        with self.assertRaisesRegex(RuntimeError, "request 42 failed: status 409"):
            self.bridge.event({"event": "error", "id": 42, "status": 409})

    def test_delivery_receipt_is_not_a_prompt(self):
        q = {"goal": "guardar", "past": ["WAIT"], "size": [800, 600]}
        self.assertEqual(
            turn_payload(q, "minimal"), turn_payload(dict(q, receipt=291), "minimal")
        )

    def test_group_width_receipt_survives_revisions(self):
        for widths in ([2, 2, 0], [1, 2, 1], None):
            with self.subTest(widths=widths):
                self.bridge = Bridge(
                    self.screen,
                    self.mlx,
                    None,
                    effort="low",
                    changes=2,
                    depth=1,
                    resume=True,
                    grouped=True,
                )
                for n in range(1, 5):
                    self.frame(n)
                    self.ask(
                        n,
                        past=["WAIT"] if n >= 3 else [],
                        **({"parent": n - 1} if n % 2 == 0 else {}),
                    )
                    if n % 2 == 0:
                        self.event("discard", n - 1)
                    self.event("accepted", n)
                    if n == 2:
                        self.event(
                            "result",
                            n,
                            step=0,
                            eos=True,
                            finish="eos",
                            message="WAIT",
                            changes=[1],
                            memory=[],
                        )
                result = {
                    "step": 0,
                    "eos": True,
                    "finish": "eos",
                    "message": "DONE",
                    "changes": [3],
                    "earlier": [1],
                    "memory": [[2, 2]],
                    "view_groups": widths,
                }
                if widths == [2, 2, 0]:
                    self.event("result", 4, **result)
                else:
                    with self.assertRaisesRegex(ValueError, "group widths"):
                        self.event("result", 4, **result)

    def test_transition_wrong_order(self):
        self.bridge = Bridge(self.screen, self.mlx, None, effort="low", changes=2)
        for n in range(1, 4):
            self.frame(n)
            self.ask(n, **({"parent": n - 1} if n > 1 else {}))
            if n > 1:
                self.event("discard", n - 1)
            self.event("accepted", n)
        with self.assertRaisesRegex(ValueError, "image order"):
            self.event(
                "result",
                3,
                step=0,
                eos=True,
                finish="eos",
                message="DONE",
                changes=[2, 1],
            )
        for d, c in [(2, 1), (0, 3), (0, True)]:
            with self.assertRaises(ValueError):
                Bridge(
                    self.screen, self.mlx, None, effort="minimal", depth=d, changes=c
                )

    def test_journal(self):
        self.bridge = Bridge(
            self.screen, self.mlx, lambda q: q["goal"], effort="minimal", depth=2
        )
        delivered = []
        for k in range(1, 5):
            self.frame(k)
            self.ask(k, past=delivered.copy())
            payload = self.mlx.messages[-1]["payload"]
            self.assertEqual(payload["after"], k - 1)
            self.assertEqual(len(payload["scope"]), 64)
            self.event("accepted", k)
            self.event(
                "result",
                k,
                step=0,
                finish="eos",
                eos=True,
                message="TYPE wrong",
                memory=[[i, i] for i in range(max(1, k - 2), k)],
            )
            delivered.append("TYPE wrong")
        self.frame(5)
        self.ask(5, past=delivered, seq=2)
        self.assertEqual(self.mlx.messages[-1]["payload"]["after"], 0)
        self.event("accepted", 5)
        with self.assertRaises(ValueError):
            self.event(
                "result",
                5,
                step=0,
                finish="eos",
                eos=True,
                message="DONE",
                memory=[[4, 4]],
            )

    def test_unapplied_journal_response(self):
        self.bridge = Bridge(
            self.screen, self.mlx, lambda q: q["goal"], effort="low", depth=1
        )
        self.frame(1)
        self.ask(1)
        self.event("accepted", 1)
        self.event(
            "result", 1, step=0, finish="eos", eos=True, message="TYPE stale", memory=[]
        )
        self.frame(2)
        self.ask(2, parent=1)
        self.assertEqual(self.mlx.messages[-1]["payload"]["after"], 0)
