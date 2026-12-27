"""A partial replay must not become a completed task when evidence changes."""

import unittest

from desktop_reaim_view import story


class DoubleReplay(unittest.TestCase):
    def setUp(self):
        self.data = {
            "seen": ["ok", "82", "82"],
            "triggers": ["typing", "token", "idle", "idle"],
            "token_cut": True,
            "in_between": 0,
            "cancelled_executed": 0,
            "math": True,
            "untouched": True,
            "late_presses": 0,
            "prefix": "Ape",
            "count": 3,
            "typing_cut": True,
            "prefix_verified": True,
            "partial_sent": True,
            "intended": "Apertura",
            "complete": True,
            "saved": True,
        }

    def render(self, **kw):
        return story("A", "left", self.data | kw)

    def test_two_interventions_required(self):
        self.assertEqual(self.render()["status"], "ok")
        self.assertEqual(self.render(complete=False, saved=False)["status"], "fail")
        alt = self.render(
            seen=["_", "82", "82"],
            prefix="",
            count=0,
            intended="",
            typing_cut=False,
            prefix_verified=False,
            partial_sent=False,
            complete=False,
            triggers=["idle", "token"],
        )
        self.assertEqual((alt["status"], alt["cue"][0]), ("partial", "cancel_ack"))

    def test_inconsistent_annotation(self):
        for bad in [
            {"seen": ["ok", "82", "7"]},
            {"triggers": ["token", "typing"]},
            {"count": 1},
            {"prefix": "BBB"},
            {"token_cut": False},
            {"in_between": 1},
            {"saved": False},
            {"late_presses": 1},
            {"partial_sent": False},
            {"cancelled_executed": 1},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.render(**bad)
