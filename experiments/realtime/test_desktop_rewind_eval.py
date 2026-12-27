import base64
import copy
import unittest

from desktop_rewind_eval import BLOCKS, ORDER, QUESTION, check, digest, inputs


def dataset():
    blobs = [bytes([k]) for k in range(15)]
    views = {digest(b): base64.b64encode(b).decode() for b in blobs}
    return {
        "views": views,
        "starts": list(views)[:12],
        "ready": list(views)[12],
        "wait": list(views)[13:],
    }


class RewindAuditTests(unittest.TestCase):
    def test_pairs(self):
        a, b, c, d = (inputs(dataset(), arm) for arm in BLOCKS)
        self.assertEqual(a, b)
        self.assertEqual(c, d)
        self.assertEqual(
            [seq[0][1] for seq in a["seq"] + c["seq"]], dataset()["starts"]
        )
        data = dataset()
        data["views"][data["ready"]] = "QQ=="
        with self.assertRaises(ValueError):
            inputs(data, "A")

    def test_evidence(self):
        def audit(row, block="B"):
            return check(row, ["a", "b", "c"], ORDER[0], 0, "9191", block)

        row = {
            "block": "B",
            "seq": 0,
            "mode": "active",
            "sha": ["a", "b", "c"],
            "prompt": digest(QUESTION.encode()),
            "acks": 1,
            "first": 1,
            "rewind": True,
            "results": [
                ["stop", "WAIT", []],
                ["cancelled", None, None],
                ["stop", "TYPE 9191", [[1, 1]]],
            ],
            "elapsed": 10.3,
            "tokens": 42,
        }
        self.assertTrue(audit(row)["exact"])
        for field in [
            {"acks": 0},
            {"sha": ["c", "b", "a"]},
            {"block": "A"},
            {"mode": "offered"},
        ]:
            with self.assertRaises(ValueError):
                audit(row | field)
        for i, c in [
            (1, ["stop", "WAIT", [[1, 1]]]),
            (2, ["stop", "TYPE 9191", [[2, 2]]]),
            (2, ["length", "TYPE 9191", [[1, 1]]]),
        ]:
            broken = copy.deepcopy(row)
            broken["results"][i] = c
            with self.assertRaises(ValueError):
                audit(broken)
        row["results"][0][1] = "TYPE 9191"
        self.assertFalse(audit(row)["exact"])
        row["results"][0][1] = "WAIT"
        row["results"][2] = ["length", None, []]
        self.assertFalse(audit(row | {"block": "A", "rewind": False}, "A")["exact"])
