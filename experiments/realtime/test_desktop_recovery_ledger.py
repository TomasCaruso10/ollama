import unittest

from desktop_recovery_ledger import counts, label


class Ledger(unittest.TestCase):
    def test_first_done_not_a_physical_action(self):
        sent = (0, "executed", {"physical_events": 9})
        stop = (1, "reconsider", {"review": ["verify", 1]})
        end = (2, "executed", {"physical_events": 0})
        self.assertEqual(counts([sent, end]), (0, "", 1))
        self.assertEqual(counts([sent, stop, end]), (1, 0, 1))
        self.assertEqual(counts([sent, stop, sent, end]), (1, 1, 2))
        with self.assertRaises(ValueError):
            counts([sent, stop, stop, end])

    def test_only_safe_labels(self):
        for s in ["=SUM()", None, "", "  ", " +3", "@x", "-5", "\t2", "x\n+y"]:
            with self.assertRaises(ValueError):
                label(s)
        self.assertEqual(label("Cuenta: 4+2=6"), "Cuenta: 4+2=6")

    def test_diagnostic_conditions_are_not_episodes(self):
        import csv

        from desktop_recovery_ledger import comparison
        from test_desktop_recovery_diagnostic import table

        replies = {mode: table() for mode in "NOABC"}
        rows = [
            (k, v, None, "a" * 64, "b" * 64, None)
            for k, r in table().items()
            for v in r
        ]
        replies["C"]["Traslado"]["DONE"] = "UNKNOWN"
        data = list(
            csv.DictReader(
                comparison(rows, replies).decode("utf-8-sig").splitlines(),
                delimiter=";",
            )
        )
        self.assertEqual(len(data), 32)
        self.assertEqual(sum(r["serie"] == "dirigido" for r in data), 2)
        self.assertEqual(
            next(r["C_actual_actual"] for r in data if r["caso"] == "Traslado"),
            "UNKNOWN",
        )
        with self.assertRaises(ValueError):
            comparison(rows[:-1] + rows[-2:-1], replies)
        with self.assertRaises(ValueError):
            comparison(rows, replies | {"X": table()})
        replies["A"]["0"]["SAVE"] = "=INPUT()"
        with self.assertRaises(ValueError):
            comparison(rows, replies)
