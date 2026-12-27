import unittest

from desktop_recovery_verdict import CASES, moments


def sample():
    spec = CASES["revHold3/briefright"]
    events = []
    for index, (rid, line) in enumerate(zip(spec["ids"], spec["replies"], strict=True)):
        start = {"id": rid, "idx": index}
        if index == 1:
            start["review"] = ["verify", 1]
        events.append((index * 3, "ask", start))
        events.append(
            (
                index * 3 + 1,
                "result",
                dict(start, text=line, sha=str(index), reason="stop"),
            )
        )
        if index == 0:
            events.append((2, "reconsider", {"id": rid, "review": ["verify", 1]}))
        else:
            events.append(
                (
                    index * 3 + 2,
                    "executed",
                    {"id": rid, "physical_events": int(index == 1)},
                )
            )
    return events, spec


class Verdict(unittest.TestCase):
    def test_not_every_proposal_was_delivered(self):
        log, spec = sample()
        records, keys = moments(log, spec)
        self.assertEqual(keys, ["KEY CTRL+S"])
        self.assertEqual([f["s"] for f in records], [0, 3, 6])
        del log[5]
        with self.assertRaises(ValueError):
            moments(log, spec)

    def test_changed_prompt_rejected(self):
        for i, key, val in (
            (1, "text", "WAIT"),
            (3, "review", ["length", 1]),
            (4, "reason", "length"),
            (4, "idx", 50),
        ):
            log, spec = sample()
            log[i][2][key] = val
            with self.assertRaises(ValueError):
                moments(log, spec)
