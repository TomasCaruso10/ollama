import unittest

from desktop_recovery_inventory import MEMORY, ORDERS, expected, packet, plain, review
from desktop_reuse import fingerprint


def fixture(order):
    prior = ["names", None, "MOVE 12 24", "TYPE sample"]
    base = {
        "seq": 1,
        "goal": "Read the list",
        "past": [],
        "size": [800, 600],
        "partial": [],
        "focus": "pointer",
    }
    goal = base | {"targets": "names"}
    queries = [
        base,
        goal,
        goal | {"review": ["length", 1]},
        goal | {"past": prior[2:3]},
        goal | {"past": prior[2:4]},
    ]
    spec = {
        "views": list("123456"),
        "prior": prior,
        "goal": base["goal"],
        "prompts": list(map(fingerprint, queries)),
    }
    rows = []
    for i, arm in enumerate(order):
        off = i * 5
        results = [*prior, "ONE" if arm == "A" else "TWO"]
        for n, answer in enumerate(results, 1):
            q = packet(spec, n, off, results[: n - 1])
            rows.append(
                {
                    "id": n + off,
                    "arm": arm,
                    "step": n,
                    "packet": fingerprint(q),
                    "prompt": fingerprint(plain(q)),
                    "memory": [[off + t, off + t] for t in MEMORY[n - 1]],
                    "lock": "frozen",
                    "reply": answer,
                    "reason": "length" if n == 2 else "stop",
                    "image": expected(spec, arm, n),
                }
            )
    return spec, rows


class InventoryTest(unittest.TestCase):
    def test_fifth_only_and_no_expected_action_in_the_query(self):
        for order in ORDERS:
            s, r = fixture(order)
            self.assertEqual(review(s, "frozen", order, r), {"A": "ONE", "B": "TWO"})
            self.assertEqual([x["image"] for x in r[:4]], [x["image"] for x in r[5:9]])
            self.assertNotEqual(r[4]["image"], r[9]["image"])
            self.assertEqual(r[4]["prompt"], r[9]["prompt"])
            payload = packet(s, 5, 5, s["prior"])
            self.assertEqual(
                (payload["id"], payload["receipt"], payload["past"]),
                (10, 9, ["MOVE 12 24", "TYPE sample"]),
            )
            self.assertNotIn("review", payload)
            self.assertEqual(
                set(payload),
                {
                    "id",
                    "idx",
                    "goal",
                    "seq",
                    "size",
                    "partial",
                    "past",
                    "targets",
                    "focus",
                    "receipt",
                },
            )

    def test_drift_rejected(self):
        for n, change in [
            (0, {"reply": "other"}),
            (1, {"reason": "stop"}),
            (2, {"memory": [[1, 1]]}),
            (3, {"packet": "other"}),
            (4, {"prompt": "other"}),
            (5, {"arm": "A"}),
            (7, {"image": "9"}),
            (8, {"lock": "old"}),
            (9, {"image": "5"}),
            (9, {"memory": [[3, 3], [4, 4]]}),
            (9, {"reason": "length"}),
        ]:
            with self.subTest(change=change):
                s, r = fixture("AB")
                r[n].update(change)
                with self.assertRaises(ValueError):
                    review(s, "frozen", "AB", r)

    def test_last_limit_counts_and_aborts_are_not_replayed(self):
        s, r = fixture("BA")
        r[4].update(reply=None, reason="length")
        self.assertEqual(review(s, "frozen", "BA", r), {"B": None, "A": "ONE"})
        with self.assertRaises(ValueError):
            review(s, "frozen", "BA", r[:-1])
        with self.assertRaises(ValueError):
            packet(s, 5, 0, [*s["prior"][:3], "TYPE other"])
