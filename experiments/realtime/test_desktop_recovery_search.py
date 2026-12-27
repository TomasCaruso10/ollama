import unittest

from desktop_recovery_search import NAMES, designs, lab, names
from desktop_recovery_search_check import DESIGN, sequence
from desktop_recovery_second import design


def turn(i, text, sent=True, reason="stop"):
    return {"answer": text, "frame": str(i), "reason": reason, "delivered": sent}


def recovery():
    return [
        turn(1, "TYPE sur66.txt"),
        turn(2, None, False, "cancelled"),
        turn(3, "CLICK 590 27"),
        turn(4, "CLICK 320 110"),
        turn(5, "KEY F2"),
        turn(6, "TYPE sur66.txt"),
        turn(7, "KEY ENTER"),
    ]


class Search(unittest.TestCase):
    def test_fixture_does_not_change_the_request(self):
        old = lab.freeze()
        reference = design()[2]["tasks"][1]
        rows = [r for group in designs() for r in group["tasks"]]
        self.assertEqual(len(rows), 8)
        self.assertEqual(len(set(NAMES)), 8)
        self.assertEqual(
            sum(
                sum(a != b for a, b in zip(reference[-1], r[-1], strict=True)) == 1
                for r in rows
            ),
            4,
        )
        for row in rows:
            self.assertEqual(reference[1:4], row[1:4])
            self.assertNotEqual(reference[-1], row[-1])
        with self.assertRaises(RuntimeError), names():
            self.assertEqual(lab.freeze(), DESIGN)
            raise RuntimeError("no next pair")
        self.assertEqual(lab.freeze(), old)

    def test_complete_path_requires_outcome_and_confirmation(self):
        trials = recovery()
        marks = [3, 4, 6]
        self.assertTrue(sequence(trials, "sur66.txt", marks, True)["recovered"])
        self.assertFalse(sequence(trials, "sur66.txt", marks, False)["recovered"])
        self.assertFalse(sequence(trials[:-1], "sur66.txt", marks, True)["recovered"])
        self.assertFalse(sequence(trials, "sur66.txt", [0, 0, 0], True)["recovered"])
        self.assertFalse(sequence(trials, "sur66.txt", [3, 0, 0], True)["recovered"])
        self.assertTrue(sequence(trials, "sur66.txt", [3, 0, 0], False)["search"])

    def test_untethered_and_cancelled_frames(self):
        for mark in (
            [0, 3, 6],
            [1, 4, 6],
            [2, 4, 6],
            [3, 3, 6],
            [3, 4, 5],
            [3, 0, 6],
            [4, 5, 6],
            [3, 4, 12],
            [True, 4, 6],
        ):
            with self.subTest(mark=mark), self.assertRaises(ValueError):
                sequence(recovery(), "sur66.txt", mark, True)
        for idx, replacement in [
            (2, turn(3, "WAIT")),
            (2, turn(1, "CLICK 3 4")),
            (3, turn(3, "KEY F2")),
            (5, turn(6, "TYPE otro.txt")),
        ]:
            trials = recovery()
            trials[idx] = replacement
            with self.assertRaises(ValueError):
                sequence(trials, "sur66.txt", [3, 4, 6], True)
