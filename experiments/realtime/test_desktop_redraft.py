import unittest

from desktop_redraft import ORDER, design, seal
from desktop_redraft_check import NATIVE, check_slots


def frame(n, sha):
    return (n / 10, "frame", {"idx": n, "captured": n / 10, "sha": sha})


def reserve(n, i, sha):
    return (
        n / 10,
        "reserve",
        {"id": i, "seq": 1, "idx": n, "sha": sha, "goal": "arco"},
    )


def withdraw(i, t):
    return [
        (t, "withdraw", {"id": i, "reason": "frame"}),
        (t + 0.01, "retired", {"id": i}),
    ]


def proof():
    return [
        frame(1, "a"),
        reserve(1, 3, "a"),
        *withdraw(3, 0.2),
        frame(2, "b"),
        *[frame(n, "a") for n in range(3, 8)],
        reserve(7, 4, "a"),
        frame(8, "a"),
        (0.8, "ask", {"id": 4, "seq": 2, "idx": 8, "reserved_idx": 7, "goal": "arco"}),
    ]


class Redraft(unittest.TestCase):
    def test_same_conditions_on_native(self):
        self.assertEqual(seal("reserve-minimal"), NATIVE)
        for args in ORDER.values():
            self.assertEqual(
                design(*args, "reserve-minimal"),
                design(*args) | {"mode": "reserve-minimal"},
            )
        self.assertRaises(ValueError, design, "delta", "renew", "unsupported")

    def test_returning_frame_needs_new_id(self):
        self.assertEqual(check_slots(proof(), True), (2, 1, 1))
        self.assertRaises(ValueError, check_slots, proof(), False)
        stale = proof()
        stale[-1][2].update(id=3, reserved_idx=1)
        self.assertRaises(ValueError, check_slots, stale, True)

    def test_previous_must_end(self):
        rows = [r for r in proof() if r[1] != "retired"]
        self.assertRaises(ValueError, check_slots, rows, True)
        rows = proof()
        rows[2][2]["reason"] = "text"
        self.assertRaises(ValueError, check_slots, rows, True)

    def test_transient_during_new_lease(self):
        data = proof()
        data[-1][2].update(idx=10)
        data[-1:-1] = [frame(9, "c"), frame(10, "a")]
        self.assertRaises(ValueError, check_slots, data, True)

    def test_stale_or_short_observation(self):
        bad = proof()
        bad[2] = (-5, *bad[2][1:])
        self.assertRaises(ValueError, check_slots, bad, True)
        short = proof()
        short[6] = frame(4, "b")
        self.assertRaises(ValueError, check_slots, short, True)

    def test_no_reuse_on_late_flip(self):
        seq = proof()[:-1] + withdraw(4, 0.9)
        self.assertEqual(check_slots(seq, True), (2, 2, 0))
        self.assertRaises(ValueError, check_slots, seq + [reserve(8, 9, "a")], True)
