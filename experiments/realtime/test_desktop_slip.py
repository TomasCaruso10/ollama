import unittest

from desktop_slip import Counter


class Interference(unittest.TestCase):
    def test_trigger_does_not_see_text_or_destination(self):
        c = Counter()
        events = []
        for key, op in enumerate(
            ("CLICK", "TYPE", "TYPE", "MOVE", "TYPE", "TYPE", "TYPE")
        ):
            self.assertFalse(c.advance("execute", {"id": key, "op": op}))
            if c.advance("interrupted" if key == 2 else "executed", {"id": key}):
                events.append(key)
            self.assertFalse(c.advance("executed", {"id": key}))
        self.assertEqual(events, [5])
