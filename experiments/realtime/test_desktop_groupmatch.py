import base64
import copy
import unittest
from unittest.mock import Mock

from desktop_groupmatch import complete, digest, payload, schedule, signature, validate


class Paired(unittest.TestCase):
    def test_controls(self):
        common = ("Instrucción", [800, 600], ["WAIT"])
        a = payload(*common, "history", "sha", 3)
        b = payload(*common, "grouped", "sha", 3)
        self.assertEqual(signature(a), signature(b))
        self.assertNotEqual(signature({**a, "text": "algo"}), signature(b))
        self.assertEqual(sorted(schedule(817)), list(range(6)))
        self.assertNotEqual(schedule(817), schedule(728))

    def test_frozen(self):
        v = b"data"
        key = digest(v)
        item = {
            "images": {key: base64.b64encode(v).decode()},
            "seq": [([key] * 4, "hi", [800, 600])] * 6,
        }
        validate(item)
        bad = copy.deepcopy(item)
        bad["images"][key] = "WA=="
        with self.assertRaisesRegex(ValueError, "tampered"):
            validate(bad)
        with self.assertRaisesRegex(ValueError, "shape"):
            validate({**item, "labels": []})

    def test_revisions_leave_only_one_result(self):
        packets = []
        for i in range(1, 4):
            packets.append({"event": "observed", "frame": i, "sha256": str(i)})
            if i != 1:
                packets.append({"event": "discard", "frame": i - 1, "id": i - 1})
            packets.append({"event": "accepted", "frame": i, "id": i})
        end = {
            "event": "result",
            "frame": 3,
            "id": 3,
            "body": {
                "step": 0,
                "finish": "eos",
                "eos": True,
                "message": "WAIT",
                "changes": [1, 2],
                "memory": [],
            },
        }
        packets.append(end)
        keys = ["1", "2", "3"]

        def decode(rows):
            link = Mock()
            link.receive.side_effect = rows
            return complete(
                link,
                1,
                keys,
                payload("observe", [800, 600], [], "history", "scope", 0),
                {"images": {k: "demo" for k in keys}},
            )

        self.assertEqual(decode(packets)["record"]["message"], "WAIT")
        with self.assertRaisesRegex(ValueError, "expired"):
            decode(packets[:-1] + [{**end, "frame": 1, "id": 1}])
        with self.assertRaisesRegex(ValueError, "receipt"):
            decode([packets[2]] + packets)
        with self.assertRaisesRegex(ValueError, "context"):
            decode(packets[:-1] + [{**end, "body": {**end["body"], "changes": [2, 1]}}])
