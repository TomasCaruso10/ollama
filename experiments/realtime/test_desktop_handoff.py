import base64
import copy
import unittest

from desktop_handoff import Handoff


class Adapter:
    def __init__(self, answer):
        self.answer = answer
        self.seen = []

    def run(self, q, jpeg, live, progress):
        self.seen.append(copy.deepcopy(q))
        progress({"count": 1})
        return self.answer


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.first = Adapter({"reason": "stop", "text": "WRONG"})
        self.second = Adapter({"reason": "stop", "text": "DONE"})
        self.provider = Handoff({"A": self.first, "B": self.second}, "A", "B", 1)
        self.q = {
            "id": 1,
            "idx": 3,
            "seq": 1,
            "past": [],
            "size": [800, 600],
            "goal": "Cambiar",
        }
        self.jpeg = base64.b64encode(b"test").decode()
        self.seen = []

    def probe(self, current=True):
        return self.provider.run(self.q, self.jpeg, lambda: current, self.seen.append)

    def test_transition(self):
        self.assertEqual(self.probe(), self.first.answer)
        self.q["seq"] = 2
        self.q["partial"] = [{"sent": "No"}]
        self.assertEqual(self.probe(), self.first.answer)
        self.q["past"] = ["CLICK 10 200"]
        self.assertEqual(self.probe(), self.second.answer)
        self.assertEqual(self.second.seen, [self.q])
        self.assertEqual([p["adapter"] for p in self.seen], ["A", "A", "B"])
        self.assertEqual(3, len({p["envelope"] for p in self.seen}))

    def test_no_substitution(self):
        self.assertEqual("cancelled", self.probe(False)["reason"])
        self.assertEqual([], self.second.seen)
        self.first.answer = {"reason": "invalid", "text": "definitely not a command"}
        self.assertEqual(self.probe(), self.first.answer)
        self.assertEqual([], self.second.seen)

    def test_return_is_not_a_semantic_router(self):
        ports = {"A": self.first, "B": self.second}
        for invalid in [-1, 1, 41, True]:
            with self.assertRaises(ValueError):
                Handoff(ports, "A", "B", 1, resume=invalid)
        self.provider = Handoff(ports, "A", "B", 1, resume=2)
        self.second.answer = {"reason": "stop", "text": "TYPE 0000"}
        for past in [
            [],
            ["WAIT"],
            ["WAIT", "TYPE 0000"],
            ["WAIT", "TYPE 0000", "CLICK 2 2"],
        ]:
            self.q["past"] = past
            self.probe()
        self.assertEqual([e["adapter"] for e in self.seen], ["A", "B", "A", "A"])
        self.assertEqual(self.first.seen[-2]["past"], ["WAIT", "TYPE 0000"])
