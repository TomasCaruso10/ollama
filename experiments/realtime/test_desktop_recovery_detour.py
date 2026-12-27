import unittest

from desktop_recovery_detour import ACTIONS, timeline


def events():
    rows = [(20.0, "ask", {"id": 1, "idx": 1, "seq": 1, "goal": "rename"})]
    for i in range(23, 34):
        rows.append((float(i), "frame", {"idx": i, "sha": f"image{i}"}))
        rows.append((i + 0.1, "ask", {"id": i, "idx": i, "seq": 1, "goal": "rename"}))
        rows.append(
            (
                i + 0.2,
                "result",
                {
                    "id": i,
                    "idx": i,
                    "sha": f"image{i}",
                    "reason": "stop" if i in ACTIONS else "cancelled",
                    "text": ACTIONS.get(i),
                },
            )
        )
        if i in ACTIONS:
            rows.append(
                (
                    i + 0.5,
                    "executed",
                    {
                        "id": i,
                        "physical_events": 1,
                        "first_press": i + 0.3,
                        "last_press": i + 0.4,
                    },
                )
            )
    return [
        *rows,
        (34, "frame", {"idx": 34, "sha": "last"}),
        (34.1, "end", {"reason": "budget"}),
    ]


class Detour(unittest.TestCase):
    def test_final_frame_is_not_shown_as_a_decision(self):
        scene = timeline(events())
        self.assertEqual(scene["elapsed"], 10)
        self.assertEqual(len(scene["frames"]), 10)
        self.assertIsNone(scene["frames"][-1]["act"])
        self.assertEqual(scene["frames"][-1]["sha"], "last")

    def test_refuse_invalid_timelines(self):
        for kind, overrides in [
            ("ask", {"goal": "other"}),
            ("ask", {"seq": 2}),
            ("result", {"sha": "different"}),
            ("result", {"idx": 24}),
            ("result", {"text": "KEY ALT"}),
            ("executed", {"first_press": 1}),
            ("executed", {"physical_events": 0}),
            ("end", {"reason": "done"}),
        ]:
            sample = events()
            next(v for _, k, v in sample if k == kind).update(overrides)
            with (
                self.subTest(kind=kind, overrides=overrides),
                self.assertRaises(ValueError),
            ):
                timeline(sample)
        sample = events()
        del sample[-2]
        with self.assertRaises(ValueError):
            timeline(sample)
