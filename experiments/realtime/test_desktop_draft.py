import threading
import time
import unittest

import test_desktop_integration as transport
from desktop_draft import WriteAhead, draft_prefix
from desktop_input import TextInput
from desktop_policy import operator


class DraftTest(unittest.TestCase):
    def test_prefix_only(self):
        base = {"size": [800, 600], "past": []}
        for s in [
            "Renombrá la pieza",
            "Cambio. Cambio.",
            "[img-0]",
            "order: 🪟",
            "Goal",
            "t",
        ]:
            first = draft_prefix(operator, dict(base, goal=s))
            second = draft_prefix(operator, dict(base, goal=s + " in blue"))
            self.assertTrue(second["Prompt"].startswith(first["Prompt"]))
            self.assertTrue(first["Prompt"].endswith(s))
            self.assertEqual(set(first), {"prepare_only", "Prompt", "text_prefix"})
            self.assertTrue(first["text_prefix"] and first["prepare_only"])
        with self.assertRaises(ValueError):
            draft_prefix(operator, dict(base, goal=" "))

    def test_generated_token(self):
        class Fake:
            def exchange(self, p, live):
                return [{"token": 99, "text_prefix": True, "tokens": 123}]

        b = WriteAhead.__new__(WriteAhead)
        b.question = lambda q: q["goal"]
        b.link = Fake()
        with self.assertRaises(ValueError):
            b.prime({"goal": "test"}, lambda: True)

    def test_continuous_edit(self):
        channel = TextInput()
        channel.submit("draft", "A")
        stages = []
        actions = []
        ready = threading.Event()

        class Empty:
            def prime(self, q, live):
                stages.append(q["goal"])
                if q["goal"] == "A":
                    channel.submit("draft", "AB")
                    for _ in range(100):
                        if not live():
                            return {"reason": "cancelled", "text": None}
                        time.sleep(0.01)
                    raise TimeoutError("cancel")
                ready.set()
                return {
                    "reason": "prepared",
                    "text": None,
                    "stage": {"text_prefix": True, "tokens": 25, "cached": 20},
                }

            def run(self, q, jpeg, live, progress):
                actions.append(q["goal"])
                progress({})
                return {"text": "DONE", "reason": "stop"}

        def enter():
            if ready.wait(2):
                time.sleep(0.2)
                channel.submit("commit", "ABC")

        thread = threading.Thread(target=enter, daemon=True)
        thread.start()
        report, _ = transport.MonitorTest().run_lab(
            Empty(), channel, lambda *args: True
        )
        thread.join(2)
        self.assertEqual(stages, ["A", "AB"])
        self.assertEqual(actions, ["ABC"])
        self.assertEqual(report["draft_revoked"], 1)
        self.assertEqual(report["draft_prefill"], [[25, 20]])
        self.assertEqual(report["draft_actions"], 0)
        self.assertEqual(report["executed"], ["DONE"])
