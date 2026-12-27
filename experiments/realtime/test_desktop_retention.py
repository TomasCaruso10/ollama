import base64
import unittest

from desktop_retention import digest, outcome, query, samples


class FrozenProbe(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.x, self.y, self.end = keys = [
            digest(bytes([n])) for n in range(5)
        ]
        self.data = {
            "starts": keys[:2],
            "wait": keys[2:4],
            "ready": keys[-1],
            "views": {
                k: base64.b64encode(bytes([i])).decode() for i, k in enumerate(keys)
            },
        }

    def test_same_last_image_permutation(self):
        design = samples(self.data, 2, ["rolling", "anchor", "without"], 923)
        self.assertEqual(len(design), 6)
        self.assertEqual(
            {tuple(row[1:]) for _, row in design}, {(self.x, self.y, self.end)}
        )
        self.assertEqual(
            {(mode, row[0]) for mode, row in design},
            {
                (m, s)
                for s in (self.a, self.b)
                for m in ("rolling", "anchor", "without")
            },
        )
        self.data["views"][self.x] = self.data["views"][self.y]
        with self.assertRaises(ValueError):
            samples(self.data, 2, ["anchor"], 923)

    def test_no_false_success(self):
        seq = [self.a, self.x, self.y, self.end]
        turns = [
            {
                "frame": 1 + j,
                "sha": k,
                "memory": mem,
                "cached": 0,
                "tokens": 12,
                "first": 0.03,
                "elapsed": 0.5,
                "finish": "eos",
                "eos": True,
                "message": "WAIT" if j != 3 else "TYPE 5500",
            }
            for j, (k, mem) in enumerate(
                zip(
                    seq, [[], [[1, 1]], [[1, 1], [2, 2]], [[1, 1], [3, 3]]], strict=True
                )
            )
        ]
        row = {"rank": 0, "frames": seq, "mode": "anchor", "turns": turns}

        def check():
            return outcome(row, 0, "anchor", seq, {self.a: "5500"})["success"]

        self.assertTrue(check())
        turns[3]["memory"] = [[2, 2], [3, 3]]
        with self.assertRaises(ValueError):
            check()
        turns[3]["memory"] = [[1, 1], [3, 3]]
        turns[2]["message"] = "DONE"
        with self.assertRaises(ValueError):
            check()
        turns[2]["message"] = "WAIT"
        turns[3]["message"] = "TYPE 5501"
        self.assertFalse(check())
        turns[3].update(message="TYPE 5500", finish="length", eos=False)
        self.assertFalse(check())
        turns.pop()
        turns[-1]["message"] = "TYPE 5500"
        self.assertFalse(check())

    def test_no_answers_in_transport(self):
        class Link:
            def __init__(self, sha):
                self.sent = []
                self.rows = iter(
                    [
                        {"event": "observed", "frame": 2, "sha256": sha},
                        {"event": "accepted", "id": 2, "frame": 2},
                        {
                            "event": "step",
                            "id": 2,
                            "frame": 2,
                            "body": {"step": 0, "finish": ""},
                        },
                        {
                            "event": "result",
                            "id": 2,
                            "frame": 2,
                            "body": {
                                "step": 1,
                                "finish": "eos",
                                "eos": True,
                                "memory": [[1, 1]],
                                "message": "TYPE 9134",
                                "untrusted": "test",
                            },
                        },
                    ]
                )

            def send(self, op, **data):
                self.sent.append((op, data))

            def receive(self):
                return next(self.rows)

        link = Link(self.end)
        end = query(
            link,
            2,
            self.end,
            self.data["views"][self.end],
            "anchor",
            "minimal",
            ["WAIT"],
            "example",
        )
        self.assertNotIn("untrusted", end)
        self.assertEqual(end["message"], "TYPE 9134")
        self.assertNotIn("9134", str(link.sent))
        self.assertEqual(link.sent[1][1]["payload"]["after"], 1)
        self.assertTrue(link.sent[1][1]["payload"]["anchor"])
