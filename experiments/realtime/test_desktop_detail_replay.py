import unittest

from desktop_detail_replay import trajectory


class Intervals(unittest.TestCase):
    def replay(self, order, n=30, changed=True, last=None):
        frames = [(c.islower(), c.lower()) for c in order]
        end = len(frames) - 1 if last is None else last
        return trajectory(
            frames,
            list(range(100, len(order) + 100)),
            "a",
            {"changed": n if order[end] != "a" else 0},
            0,
            end,
            lambda x, y: (n, 72, changed),
        )

    def test_local_reappearance(self):
        self.assertEqual(
            self.replay("aBBba"), {"local_only": 101, "area": 103, "shape": 103}
        )

    def test_transient(self):
        self.assertEqual(self.replay("aaBa"), {"local_only": 102})
        self.assertEqual(self.replay("aabbaa"), {"area": 102, "shape": 102})

    def test_first_only(self):
        self.assertEqual(
            self.replay("abbbbb", changed=False), {"area": 101, "final_area": 105}
        )

    def test_do_not_read_future(self):
        self.assertFalse(self.replay("aabbc", last=1))

    def test_large(self):
        self.assertEqual(self.replay("abc", n=123), {"large": 101, "final_large": 102})
