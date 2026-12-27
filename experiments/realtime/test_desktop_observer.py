import unittest

from desktop_run import observer_flags


class ObserverFlags(unittest.TestCase):
    def test_existing(self):
        cases = ("live", "text")
        for flags, watch, typing in [
            ((), False, False),
            (("--watch",), True, False),
            (("--typing-watch",), True, True),
        ]:
            self.assertEqual(observer_flags(flags + cases), (cases, watch, typing, ""))

    def test_optional(self):
        for policy in ("detail", "cycle", "both", "stripe"):
            for flags in ((), ("--watch",), ("--typing-watch",)):
                modes = observer_flags(
                    flags + ("--observer", policy, "standing", "files")
                )
                self.assertEqual(
                    modes,
                    (("standing", "files"), True, flags == ("--typing-watch",), policy),
                )

    def test_invalid(self):
        for flags in [
            ("--observer",),
            ("--observer", "both"),
            ("--observer", "wrong", "note"),
            ("--observer", "cycle", "--observer", "both", "note"),
            ("--other", "note"),
        ]:
            with self.assertRaises(ValueError):
                observer_flags(flags)
