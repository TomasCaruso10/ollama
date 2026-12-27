import unittest

from desktop_precision import LEVELS
from desktop_reactive import turn_payload


class FineEffort(unittest.TestCase):
    def setUp(self):
        self.base = {
            "goal": "Tarea número uno",
            "past": ["MOVE 2 5"],
            "size": [800, 600],
        }

    def test_payload(self):
        old = turn_payload(self.base, "minimal")
        self.assertEqual(len(LEVELS), 9)
        for key, value in LEVELS.items():
            self.assertEqual(value, "0.0" + key[-1])
            self.assertEqual(turn_payload(self.base, value), old | {"effort": value})

    def test_no_compatible_cap(self):
        for value in LEVELS.values():
            self.assertRaises(ValueError, turn_payload, self.base, value, allowance=40)

    def test_names(self):
        for value in ["0", "0.10", "0.00", "0.٠١", "1.00", "0.04 ", "0.01<|test|>"]:
            self.assertRaises(ValueError, turn_payload, self.base, value)
