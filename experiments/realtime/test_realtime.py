import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from audit import audit
from camera import frame, position
from direct import request


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "replay"
        self.events = [[0, "start", 4, 1, 160, 2, 1, 2, {"mode": "off"}]]
        for i in range(4):
            t = i / 4
            digest = hashlib.sha256(frame(i, 4, 160)).hexdigest()
            self.events.extend(
                [
                    [t, "frame", i, digest],
                    [
                        t + 0.01,
                        "rx",
                        t + 0.009,
                        {"kind": "frame", "idx": i, "sha": digest},
                    ],
                ]
            )
            if i == 1:
                self.events.append([0.26, "submit", 1, [0, 1], 0])
            if i == 2:
                self.events.extend(
                    [
                        [0.51, "change", 1],
                        [0.52, "cancel", 1],
                        [0.53, "submit", 2, [1, 2], 1],
                        [0.54, "rx", 0.535, {"kind": "cancel_ack", "id": 1}],
                    ]
                )
        for seq in [2, 1]:
            t = 0.90 if seq == 1 else 0.80
            self.events.append(
                [
                    t,
                    "rx",
                    t,
                    {
                        "kind": "done",
                        "id": seq,
                        "text": '"DERECHA"',
                        "prompt_eval_duration": 0,
                        "eval_duration": 0,
                    },
                ]
            )
            if seq == 2:
                self.events.append([0.81, "publish", 2, 1, 3])
        self.events.extend([[1, "rx", 1, {"kind": "finished"}], [1, "end", 4, 2]])

    def score(self):
        self.path.write_text("".join(json.dumps(e) + "\n" for e in self.events))
        return audit(self.path)

    def test_late(self):
        result = self.score()
        self.assertEqual(
            (result["late"], result["published"], result["now"]), (1, 1, 1)
        )

    def test_corrupt(self):
        self.events[1][-1] = "wrong"
        with self.assertRaises(AssertionError):
            self.score()

    def test_forbidden_publish(self):
        self.events.insert(-2, [0.91, "publish", 1, 0, 3])
        with self.assertRaises(AssertionError):
            self.score()

    def test_missing_ack(self):
        del self.events[2]
        with self.assertRaises(AssertionError):
            self.score()

    def test_missing_end(self):
        self.events.pop()
        with self.assertRaises(ValueError):
            self.score()

    def test_unchanged_motion(self):
        for i in range(120):
            self.assertEqual(position(i * 5, 10), position(i * 2, 4))

    def test_prompt(self):
        a = request(["a", "b"], "izquierda o derecha")
        b = request(["b", "a"], "izquierda o derecha")
        self.assertEqual(a["Prompt"], b["Prompt"])
        self.assertEqual(a["Media"][0]["data"], b["Media"][1]["data"])
        self.assertNotIn("Format", a)
        for m in a["Media"]:
            self.assertTrue(
                a["Prompt"]
                .encode()[m["tag_offsets"][0] :]
                .startswith(f"[img-{m['id']}]".encode())
            )


if __name__ == "__main__":
    unittest.main()
