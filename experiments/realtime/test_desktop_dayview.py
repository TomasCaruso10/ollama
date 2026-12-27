import unittest

from desktop_dayview import grades, parts
from desktop_deskday_check import LABELS


class Paired(unittest.TestCase):
    def test_copy_needs_prior_result(self):
        r = {
            "operator_replaced": True,
            "physical_before_revision": False,
            "files": {
                "copy_saved": True,
                "created_empty": True,
                "renamed_preserved": True,
            },
        }
        a = grades(r, LABELS["morning"], ["9", "61"])
        self.assertEqual(a, [True, False, False, True, True, True])
        r["physical_before_revision"] = True
        self.assertEqual(
            grades(r, LABELS["morning"], ["94", "61"]),
            [False, True, True, True, True, True],
        )
        r["files"]["copy_saved"] = False
        self.assertFalse(grades(r, LABELS["morning"], ["94", "61"])[2])

    def test_pin_checkpoint(self):
        events = []
        frames = []
        checks = []
        requests = []
        for n in range(6):
            t = 100 * n
            for k in range(4):
                events.append(
                    [
                        t + k * 10,
                        "input",
                        {"kind": "commit" if k == 3 else "draft", "text": str(n)},
                    ]
                )
            events.append([t + 36, "first", {}])
            events.append([t + 40, "execute", {"op": "WAIT"}])
            frames.append([t + 78, n + 1, str(n)])
            checks.append(
                {"checkpoint": [n + 1, str(n), t + 78], "physical": 0, "close": "done"}
            )
            requests.append([str(n), None, None])
        events.append([599, "input", {"kind": "stop"}])
        r = parts(events, frames, checks, requests)
        self.assertEqual([q["last"] for q in r], list(range(1, 7)))
        self.assertEqual(r[-1]["actions"], [])
        self.assertEqual(r[-1]["first"], 536)
        mixed = [[15, "L1", "unshared"], *frames, [590, "L2", "last"]]
        self.assertEqual(parts(events, mixed, checks, requests)[-1]["last"], 6)
        stop = checks[:-1] + [checks[-1] | {"checkpoint": ["L2", "last", 590]}]
        self.assertEqual(parts(events, mixed, stop, requests)[-1]["checkpoint_ms"], 590)
        with self.assertRaises(ValueError):
            parts(events, mixed + [[591, "L1", "unshared"]], checks, requests)
        with self.assertRaises(ValueError):
            parts(events[:-1], frames, checks, requests)
        checks[2]["checkpoint"][1] = "changed"
        with self.assertRaises(ValueError):
            parts(events, frames, checks, requests)
