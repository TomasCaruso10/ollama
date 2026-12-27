import unittest

from desktop_recovery_diagnostic import DIRECTED, STATES, summary


def table():
    data = {k: {v: v} for k, v in DIRECTED.items()}
    for case in ["Marfil", *map(str, range(9))]:
        data[case] = {k: k for k in STATES}
    return data


class Diagnostic(unittest.TestCase):
    def test_pairs_and_directed_not_mixed(self):
        data = table()
        data["Traslado"]["DONE"] = "CHANGE"
        data["Formula"]["SAVE"] = "DONE"
        res = summary(data)
        self.assertEqual(
            (res["correct"], res["pairs"], res["pairs_line_only"], res["triples"]),
            (30, 10, 9, 10),
        )
        self.assertEqual(res["close_too_early"], 0)
        self.assertEqual(res["directed"]["Formula"], "DONE")

    def test_no_credit_for_changed_but_wrong_verdict(self):
        data = table()
        data["Marfil"]["SAVE"] = "CHANGE"
        data["1"]["SAVE"] = "DONE"
        data["1"]["CHANGE"] = "SAVE"
        data["3"]["CHANGE"] = "DONE"
        data["4"]["DONE"] = "SAVE"
        data["5"]["DONE"] = "CHANGE"
        data["6"]["DONE"] = "LIMIT"
        data["7"]["DONE"] = "UNKNOWN"
        data["8"]["CHANGE"] = "INVALID"
        res = summary(data)
        self.assertEqual(
            (res["correct"], res["pairs"], res["pairs_line_only"], res["triples"]),
            (21, 6, 6, 2),
        )
        self.assertEqual(
            (res["close_too_early"], res["unnecessary_change"], res["extra_save"]),
            (2, 2, 1),
        )
        self.assertEqual(res["matrix"]["CHANGE"]["INVALID"], 1)

    def test_incomplete_or_unvalidated_labels(self):
        for key in ("0", "Formula", "Marfil"):
            data = table()
            del data[key]["SAVE"]
            with self.assertRaises(ValueError):
                summary(data)
        data = table()
        data["2"]["CHANGE"] = "wait"
        with self.assertRaises(ValueError):
            summary(data)
