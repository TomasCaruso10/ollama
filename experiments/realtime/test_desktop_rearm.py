import unittest
from unittest.mock import Mock, patch

from desktop_input import TextInput
from desktop_rearm import Renewal
from desktop_redraft import Presentation, seal
from desktop_subtle import ACTIVE


class RefreshTests(unittest.TestCase):
    def test_no_instant_retry(self):
        state = Renewal(1, 0)
        for t in [0, 0.1, 0.2, 0.3]:
            self.assertFalse(state.ready(1, "a", t))
        self.assertTrue(state.ready(1, "a", 0.4))
        # Waiting for a retirement ack before the actual send is allowed.
        self.assertTrue(state.ready(1, "a", 0.5))
        state.issued()
        self.assertFalse(any(state.ready(1, "a", i / 10) for i in range(6, 21)))

    def test_back_and_forth(self):
        state = Renewal(7, 0)
        for t, s in enumerate("abaabaabab"):
            self.assertFalse(state.ready(7, s, t / 10))
        self.assertFalse(state.ready(7, "b", 1))
        self.assertFalse(state.ready(7, "b", 1.1))
        self.assertTrue(state.ready(7, "b", 1.3))

    def test_long_gap_resets(self):
        state = Renewal(1, 0)
        self.assertFalse(any(state.ready(1, "a", t) for t in (0, 0.1, 0.2, 0.6, 0.7)))
        self.assertFalse(state.ready(1, "a", 0.85))
        self.assertTrue(state.ready(1, "a", 1.0))

    def test_no_stale_revision_rearm(self):
        for s, t in [(2, 1), (1, 3.01), (1, float("nan")), (1, -1)]:
            state = Renewal(1, 0)
            self.assertFalse(state.ready(s, "a", t))
            self.assertTrue(state.used)
            self.assertFalse(any(state.ready(1, "a", i / 10) for i in range(11, 22)))

    def test_changes_are_independent_of_proposal(self):
        self.assertEqual(
            seal(), "c287e4e9a76025cf6b37f40707c1443b004ce65b5ab63c486c1e28537a649939"
        )
        for group, pages in [
            ("still", []),
            ("shift", [1]),
            ("revert", [1, 0]),
            ("twice", [1, 0]),
            ("correct", [1]),
            ("stop", [1]),
        ]:
            device = Mock()
            channel = TextInput()
            presentation = Presentation(device, channel, group)
            with patch("desktop_redraft.time.monotonic") as now:
                for t in [0, 0.91, 1.30, 2.4, 4.49]:
                    now.return_value = t
                    presentation.image()
                    self.assertFalse(channel.current(1))
                now.return_value = 4.6
                presentation.image()
                now.return_value = 5
                presentation.image()
            self.assertEqual(
                [x.args[0] for x in device.show_reference.call_args_list], pages
            )
            draft, final = channel.changes()
            self.assertEqual(draft.kind, "draft")
            self.assertEqual(draft.text, ACTIVE + "x" if group == "correct" else ACTIVE)
            self.assertEqual(final.kind, "stop" if group == "stop" else "commit")
            self.assertEqual(final.text, "" if group == "stop" else ACTIVE)
            self.assertEqual(channel.current(2), group != "stop")
