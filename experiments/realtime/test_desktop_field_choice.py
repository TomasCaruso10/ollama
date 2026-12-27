import unittest

from desktop_field_choice import ORDER, RUNS, TASKS, selection


class Selection(unittest.TestCase):
    def setUp(self):
        self.runs = {
            tag: (
                {
                    "series": series,
                    "cases": {
                        k: {"first": k, "pass": True, "limit": 1, "queries": 3}
                        for k in TASKS
                    },
                },
                {
                    "mode": mode,
                    "binary": "realtime22",
                    "event": "ready",
                    "backend": "Inkling",
                },
            )
            for tag, series, mode in RUNS
        }

    def slot(self, tag):
        return self.runs[tag][0]["cases"]["ticket"]

    def test_ties(self):
        self.assertEqual(selection(self.runs)["mode"], ORDER[0])
        self.slot("F")["queries"] = 4
        self.assertEqual(selection(self.runs)["mode"], ORDER[1])
        self.slot("D").update(limit=0, queries=10)
        self.assertEqual(selection(self.runs)["mode"], ORDER[2])
        self.slot("D").update({"pass": False})
        self.assertEqual(selection(self.runs)["mode"], ORDER[1])

    def test_changed_start(self):
        self.slot("D")["first"] = "different"
        r = selection(self.runs)
        self.assertEqual(r["distinct_initial"]["hill"]["ticket"], 2)
        self.assertEqual(
            r["counts"][ORDER[2]], {"limit": 10, "score": 10, "queries": 30}
        )

    def test_reject_wrong_variant(self):
        self.runs["A"][1]["mode"] = ORDER[2]
        self.assertRaises(ValueError, selection, self.runs)

    def test_reject_wrong_input(self):
        self.runs["D"][0]["series"] = "grove"
        self.assertRaises(ValueError, selection, self.runs)

    def test_incomplete(self):
        self.runs["A"][0]["cases"].pop("ticket")
        self.assertRaises(ValueError, selection, self.runs)
        self.runs.pop("A")
        self.assertRaises(ValueError, selection, self.runs)

    def test_invalid(self):
        self.slot("A")["limit"] = 4
        self.assertRaises(ValueError, selection, self.runs)
