"""Synthetic protocol tests. No model, real display or OS input."""

import contextlib
import io
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from desktop_audit import verify
from desktop_input import TextInput
from desktop_node import Inbox
from desktop_run import Lab
from desktop_wire import Wire


class FakeScreen:
    def image(self):
        return Image.new("RGB", (800, 600), "blue")


@contextlib.contextmanager
def isolated(path, program, fixtures):
    path.mkdir()
    yield FakeScreen()


class MonitorTest(unittest.TestCase):
    def run_lab(
        self,
        backend,
        channel,
        perform,
        *,
        watch=False,
        standby=False,
        typing_watch=False,
        pulse=False,
        detail=False,
        reflect=False,
        orient=False,
    ):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            path = Path(tmp)
            stack.enter_context(patch("desktop_run.guest", isolated))
            stack.enter_context(patch("desktop_run.perform", perform))
            # The wire is a real loopback socket; blocked writes/close affect both ends.
            listener = stack.enter_context(socket.socket())
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            peer = stack.enter_context(socket.create_connection(listener.getsockname()))
            local = stack.enter_context(listener.accept()[0])
            a = Lab(Wire(local), path, 160, 5, source=isolated, watch=watch)
            a.follow = False
            a.typing_watch = typing_watch
            a.detail = detail
            a.reflect = reflect
            a.orient = orient
            a.stage_text = hasattr(backend, "prime")
            receiver = Inbox(Wire(peer), backend)
            task = threading.Thread(target=receiver.serve, daemon=True)
            task.start()
            with contextlib.redirect_stdout(io.StringIO()):
                a.trial(
                    "loopback",
                    "empty",
                    {},
                    "Test" if reflect else "",
                    channel=channel,
                    interactive=standby,
                    standby=standby,
                    pulse=pulse,
                )
            a.out.send("end")
            a.get("bye")
            a.out.close()
            task.join(4)
            self.assertFalse(task.is_alive())
            peer.close()
            a.recv.join(2)
            report = verify(path / "loopback")
            lines = [
                json.loads(row)
                for row in (path / "loopback/events.jsonl").read_text().splitlines()
            ]
            return report, lines

    def test_orientation_has_no_keyboard(self):
        seen = []
        sent = []

        class Device:
            def run(self, q, jpeg, live, progress):
                seen.append(q)
                progress({})
                return {
                    "reason": "stop",
                    "text": "KEY Enter" if len(seen) == 1 else "DONE",
                }

        def send(screen, action, grant):
            sent.append(action.op)
            return grant()

        _, rows = self.run_lab(
            Device(), None, send, watch=True, reflect=True, orient=True
        )
        self.assertEqual(sent, ["DONE"])
        self.assertEqual(
            [v.get("targets") for v in seen], [None, "KEY Enter", "KEY Enter"]
        )
        self.assertEqual([v["past"] for v in seen], [[], [], []])
        self.assertEqual(sum(k == "orientation" for _, k, _ in rows), 1)

    def test_review_rejects_without_dispatch(self):
        seen = []
        output = []
        replies = iter(
            [
                ("length", None),
                ("stop", "CLICK"),
                ("stop", "DONE"),
                ("stop", "KEY Tab"),
                ("stop", "DONE"),
            ]
        )

        class Device:
            def run(self, q, jpeg, live, progress):
                seen.append(q)
                progress({})
                reason, text = next(replies)
                return {"reason": reason, "text": text}

        def send(screen, action, grant):
            output.append(action.op)
            return grant()

        report, rows = self.run_lab(Device(), None, send, watch=True, reflect=True)
        self.assertEqual(output, ["KEY", "DONE"])
        self.assertEqual([v["past"] for v in seen], [[], [], [], [], ["KEY Tab"]])
        self.assertEqual(
            [v.get("review") for v in seen],
            [None, ["length", 1], ["invalid", 2], ["verify", 3], None],
        )
        self.assertEqual(len({v["idx"] for v in seen}), 5)
        self.assertEqual(report["after_cancel"], 0)
        self.assertEqual(sum(k == "input" for _, k, _ in rows), 1)

    def test_delayed_output_after_a_fine_edit(self):
        text = TextInput()
        text.submit("commit", "Observe")
        flipped = threading.Event()
        received = []
        actuated = []

        class Delayed:
            def run(self, q, jpeg, live, progress):
                received.append(q)
                progress({})
                if len(received) == 1:
                    flipped.set()
                    # Complete an older answer even when cancellation wins.
                    time.sleep(0.48)
                    return {"reason": "stop", "text": "TYPE stale"}
                return {"reason": "stop", "text": "DONE"}

        def frame():
            picture = Image.new("RGB", (800, 600), "white")
            if flipped.is_set():
                picture.paste((10, 10, 10), (120, 120, 140, 140))
            return picture

        def output(screen, action, grant):
            actuated.append(action.op)
            return grant()

        guard = threading.Timer(6, text.stop)
        guard.start()
        self.addCleanup(guard.cancel)
        with patch.object(FakeScreen, "image", side_effect=frame):
            report, rows = self.run_lab(
                Delayed(), text, output, watch=True, detail=True
            )
        shifts = [v for _, kind, v in rows if kind == "revision"]
        self.assertEqual([q["seq"] for q in received], [1, 1])
        self.assertEqual(len(shifts), 1)
        self.assertLess(shifts[0]["changed"], 24)
        self.assertIn("shape", shifts[0])
        self.assertEqual(actuated, ["DONE"])
        self.assertEqual(report["after_cancel"], 0)

    def test_scene_cut_is_not_a_new_goal_or_a_completed_word(self):
        text = TextInput()
        text.submit("commit", "Check")
        changed = threading.Event()
        turns = []

        class Observer:
            def run(self, q, jpeg, live, progress):
                turns.append(q)
                progress({})
                return {
                    "reason": "stop",
                    "text": "TYPE abc" if len(turns) == 1 else "DONE",
                }

        def output(screen, action, grant):
            if action.op == "TYPE":
                self.assertTrue(grant())
                self.assertTrue(grant.emit(lambda: None))
                grant.characters += 1
                changed.set()
                self.assertFalse(grant())
                threading.Timer(0.95, text.submit, ("commit", "Confirm")).start()
                return False
            threading.Timer(0.3, text.stop).start()
            return grant()

        def screen():
            return Image.new("RGB", (800, 600), "red" if changed.is_set() else "blue")

        guard = threading.Timer(6, text.stop)
        guard.start()
        self.addCleanup(guard.cancel)
        with patch.object(FakeScreen, "image", side_effect=screen):
            report, rows = self.run_lab(
                Observer(), text, output, watch=True, standby=True, typing_watch=True
            )
        self.assertEqual([t["seq"] for t in turns], [1, 2])
        self.assertEqual(
            turns[-1]["partial"], [{"after": 0, "op": "TYPE", "sent": "a", "events": 1}]
        )
        self.assertEqual(turns[-1]["past"], [])
        self.assertEqual(report["executed"], ["DONE"])
        self.assertEqual(report["interrupted"], 1)
        self.assertEqual(report["wakes"], 0)
        self.assertEqual(
            [p["reason"] for _, k, p in rows if k == "idle"], ["scene-cut", "done"]
        )

    def test_rapid_final_after_last_observation(self):
        text = TextInput()
        text.submit("commit", "Observe")
        switched = threading.Event()

        class Instant:
            def run(self, q, jpeg, live, progress):
                progress({})
                if not switched.is_set():
                    switched.set()
                    return {"reason": "stop", "text": "TYPE stale"}
                return {"reason": "stop", "text": "DONE"}

        def screen():
            return Image.new("RGB", (800, 600), "red" if switched.is_set() else "blue")

        with patch.object(FakeScreen, "image", side_effect=screen):
            report, _ = self.run_lab(Instant(), text, lambda *args: True, watch=True)
        self.assertEqual(report["executed"], ["DONE"])
        self.assertEqual(report["confirmed"], 1)
        self.assertEqual(report["scene_revisions"], 1)
        self.assertEqual(report["cancelled"], 1)
        self.assertEqual(report["after_cancel"], 0)

    def test_standing_goal(self):
        text = TextInput()
        text.submit("commit", "Observe and continue")
        done = threading.Event()
        turns = []

        class Observer:
            def run(self, q, jpeg, live, progress):
                progress({})
                turns.append(q)
                return {"reason": "stop", "text": "DONE"}

        def accept(screen, action, grant):
            done.set()
            if len(turns) == 2:
                threading.Timer(0.25, text.stop).start()
            return grant()

        def screen():
            return Image.new("RGB", (800, 600), "red" if done.is_set() else "blue")

        guard = threading.Timer(5, text.stop)
        guard.start()
        self.addCleanup(guard.cancel)
        with patch.object(FakeScreen, "image", side_effect=screen):
            report, _ = self.run_lab(Observer(), text, accept, watch=True, standby=True)
        self.assertEqual(report["wakes"], 1)
        self.assertEqual(report["executed"], ["DONE", "DONE"])
        self.assertEqual([t["seq"] for t in turns], [1, 1])
        self.assertEqual(turns[-1]["past"], ["DONE"])

    def test_pulse_reconsiders_first_frame_not_stale_command(self):
        text = TextInput()
        text.submit("commit", "Observe and continue")
        announced = threading.Event()
        turns = []
        shots = 0

        class Observer:
            def run(self, q, jpeg, live, progress):
                turns.append(q)
                progress({})
                return {
                    "reason": "stop",
                    "text": "TYPE stale" if len(turns) == 2 else "DONE",
                }

        def accept(screen, action, grant):
            announced.set()
            if len(turns) >= 3:
                threading.Timer(0.25, text.stop).start()
            return grant()

        def frame():
            nonlocal shots
            if announced.is_set():
                shots += 1
            return Image.new("RGB", (800, 600), "red" if shots == 2 else "blue")

        guard = threading.Timer(6, text.stop)
        guard.start()
        self.addCleanup(guard.cancel)
        with patch.object(FakeScreen, "image", side_effect=frame):
            report, rows = self.run_lab(
                Observer(), text, accept, watch=True, standby=True, pulse=True
            )
        wakes = [row for _, k, row in rows if k == "wake"]
        self.assertEqual(report["wakes"], 1)
        self.assertEqual(wakes[0]["first"], turns[1]["idx"])
        self.assertEqual(report["executed"], ["DONE", "DONE"])
        self.assertEqual(report["scene_revisions"], 1)
        self.assertEqual(report["after_cancel"], 0)

    def test_edit_disarms_standby(self):
        text = TextInput()
        text.submit("commit", "Observe")
        done = threading.Event()

        class Observer:
            def run(self, q, jpeg, live, progress):
                progress({})
                return {"reason": "stop", "text": "DONE"}

        def accept(screen, action, grant):
            threading.Timer(0.22, done.set).start()
            threading.Timer(0.33, text.submit, ("draft", "unconfirmed")).start()
            threading.Timer(1.3, text.stop).start()
            return grant()

        def frame():
            return Image.new("RGB", (800, 600), "red" if done.is_set() else "blue")

        guard = threading.Timer(5, text.stop)
        guard.start()
        self.addCleanup(guard.cancel)
        with patch.object(FakeScreen, "image", side_effect=frame):
            report, _ = self.run_lab(Observer(), text, accept, watch=True, standby=True)
        self.assertEqual(report["wakes"], 0)
        self.assertEqual(report["queries"], 1)

    def test_replace_during_action(self):
        text = TextInput()
        text.submit("commit", "ABC")

        class Synthetic:
            def run(self, q, jpeg, live, progress):
                progress({})
                return {
                    "reason": "stop",
                    "text": "TYPE ABC" if q["goal"] == "ABC" else "DONE",
                }

        def act(screen, action, current):
            if action.op == "TYPE":
                text.submit("draft", "stop now")
                text.submit("commit", "stop")
            return current()

        report, rows = self.run_lab(Synthetic(), text, act)
        self.assertEqual(report["interrupted"], 1)
        self.assertEqual(report["executed"], ["DONE"])
        self.assertEqual([p["past"] for _, k, p in rows if k == "ask"], [[], []])

    def test_capture_while_typing(self):
        text = TextInput()
        text.submit("commit", "any")

        class Synthetic:
            def run(self, q, jpeg, live, progress):
                progress({})
                return {"reason": "stop", "text": "DONE" if q["past"] else "TYPE abc"}

        def delayed(screen, action, current):
            if action.op == "TYPE":
                time.sleep(0.65)
            return current()

        report, rows = self.run_lab(Synthetic(), text, delayed)
        start = next(t for t, k, p in rows if k == "execute")
        stop = next(t for t, k, p in rows if k == "executed")
        self.assertGreaterEqual(
            sum(k == "frame" and start < t < stop for t, k, p in rows), 4
        )
        self.assertEqual(report["executed"], ["TYPE abc", "DONE"])

    def test_replacement_during_compute(self):
        text = TextInput()
        text.submit("commit", "A")

        class Synthetic:
            def run(self, q, jpeg, live, progress):
                progress({})
                if q["goal"] == "A":
                    text.submit("draft", "B")
                    text.submit("commit", "C")
                    for _ in range(100):
                        if not live():
                            break
                        threading.Event().wait(0.01)
                    # Deliberately late: the backend ignores cancellation.
                    return {"reason": "stop", "text": "CLICK 9 20"}
                return {"reason": "stop", "text": "DONE"}

        visits = []

        def receive(screen, action, current):
            visits.append(action.op)
            return current()

        report, rows = self.run_lab(Synthetic(), text, receive)
        self.assertEqual(visits, ["DONE"])
        self.assertEqual(report["after_cancel"], 0)
        self.assertEqual(report["cancelled"], 1)
        self.assertEqual(
            [p["goal"] for _, event, p in rows if event == "ask"], ["A", "C"]
        )
