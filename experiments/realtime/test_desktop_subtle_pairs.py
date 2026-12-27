import unittest

from desktop_subtle_pairs import summary


def row(**kw):
    return {
        "target_change": True,
        "switch": True,
        "visible": True,
        "intact": True,
        "stale": 0,
        "typed_new": True,
        "typed_old": False,
        "saved": True,
        "old": False,
        "closed_after": True,
        "detected": False,
        "alarm": False,
        "frames": 2,
        "cancelled": 0,
        **kw,
    }


class PairTest(unittest.TestCase):
    def test_recovery(self):
        out = summary(
            [row(), row(detected=True, trigger_ms=22, details=True, saved=False)]
        )
        self.assertEqual(
            (out["early"], out["saved"], out["saved_despite_no_trigger"]), (1, 1, 1)
        )
        self.assertEqual(out["median_trigger_ms"], 22)

    def test_missing(self):
        empty = row(switch=False, visible=False, typed_new=False, saved=False)
        out = summary([empty, row(target_change=False, alarm=True)])
        self.assertEqual(
            [out[k] for k in ("planned", "exposed", "alarms", "controls")], [1, 0, 1, 1]
        )
        self.assertRaises(ValueError, summary, [row(stale=1)])
        self.assertRaises(ValueError, summary, [row(detected=True, visible=False)])
