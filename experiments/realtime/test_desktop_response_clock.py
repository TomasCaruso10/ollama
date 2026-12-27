"""Replacement timing: a quick receipt is not the next physical event."""

import unittest

from desktop_response_clock import inspect, phases, summarize


def edit(s, t, kind="commit"):
    return (t + 0.01, "input", {"seq": s, "received": t, "kind": kind})


def ask(s, t, op="ask"):
    return (t, op, {"seq": s, "id": s})


def measure(s, last=1.99, event="interrupted", trip=None):
    return (
        last + 0.05,
        event,
        {
            "id": s,
            "seq": s,
            "first_press": last - 0.04,
            "last_press": last,
            "physical_events": 2,
            "typing_watch": {"trip": trip},
        },
    )


def cut(key, t, why="text"):
    return [
        (t, "revision", {"id": key, "reason": why}),
        (t + 0.1, "cancel_ack", {"id": key}),
    ]


def with_edit():
    return [
        edit(1, 0),
        ask(1, 1),
        *cut(1, 2.005),
        edit(2, 2, "draft"),
        edit(3, 2.25, "draft"),
        edit(4, 3),
    ]


class Replacement(unittest.TestCase):
    def test_first_physical_ticket_not_earlier_wait(self):
        steps = [{"eval_us": 2600000, "prefill_us": 1200000, "eval_count": 12}]
        rows = with_edit() + [
            ask(4, 3.1),
            (3.7, "result", {"id": 4, "rx": 3.64}),
            (4, "ask", {"seq": 4, "id": 9}),
            (7.95, "result", {"id": 9, "rx": 7.90, "steps": steps}),
            (
                8.1,
                "executed",
                {
                    "seq": 4,
                    "id": 9,
                    "physical_events": 1,
                    "first_press": 8,
                    "last_press": 8.02,
                },
            ),
        ]
        _, links = inspect(rows)
        phases(rows, links)
        first = links[0]
        self.assertAlmostEqual(first["dispatch"], 0.1)
        self.assertEqual(first["ticket"], 9)
        self.assertEqual(first["phases"]["to_ticket"], 1)
        self.assertAlmostEqual(first["phases"]["ticket_rx"], 3.9)
        self.assertEqual(first["phases"]["generate"], 2.6)
        self.assertEqual(first["generated"], 12)
        first["reaction"] += 0.2
        with self.assertRaises(ValueError):
            phases(rows, links)
        rows[-2][2]["rx"] = 8.01
        with self.assertRaises(ValueError):
            phases(rows, links)

    def test_new_action_measured_at_start_not_receipt(self):
        marks, nexts = inspect(with_edit() + [ask(4, 4), measure(4, 8, "executed")])
        self.assertEqual((len(marks), len(nexts)), (1, 1))
        self.assertEqual(marks[0]["to"], 4)
        self.assertAlmostEqual(marks[0]["ack"], 0.105)
        self.assertAlmostEqual(nexts[0]["reaction"], 4.96)
        self.assertAlmostEqual(nexts[0]["total"], 5.96)
        self.assertEqual(nexts[0]["dispatch"], 1)

    def test_no_following_event_counted(self):
        marks, links = inspect(with_edit())
        stats = summarize({"run": {"cuts": marks, "following": links}})
        self.assertEqual(stats["counts"]["no_physical_event"], 1)
        self.assertNotIn("reaction", stats["spans"])

    def test_stop_is_not_a_replacement(self):
        rows = [edit(1, 0), ask(1, 1), *cut(1, 2.003), edit(2, 2, "stop"), edit(3, 3)]
        marks, links = inspect(rows)
        self.assertFalse(links)
        self.assertEqual(marks[0]["into"], "stop")

    def test_not_a_committed_order(self):
        rows = [edit(1, 0, "draft"), ask(1, 1, "prime"), *cut(1, 2.005), edit(2, 2)]
        marks, links = inspect(rows)
        self.assertFalse(links)
        self.assertEqual(marks[0]["route"], "draft")
        with self.assertRaises(ValueError):
            inspect(
                [edit(1, 0, "draft"), ask(1, 1, "prime"), measure(1, 2, "executed")]
            )

    def test_partial_cut_verified_against_local_timestamp(self):
        rows = [edit(1, 0), ask(1, 1), edit(2, 2), measure(1)]
        marks, links = inspect(rows)
        self.assertAlmostEqual(marks[0]["margin"], 0.01)
        self.assertEqual(links[0]["seq"], 2)
        with self.assertRaises(ValueError):
            inspect(rows[:-1] + [measure(1, 2.00001)])

    def test_unrelated_revisions_and_sensor_trips(self):
        marks, links = inspect([edit(1, 0), ask(1, 1), *cut(1, 2, "scene"), ask(2, 3)])
        self.assertFalse(marks or links)
        marks, _ = inspect([edit(1, 0), ask(1, 1), measure(1, trip=3)])
        self.assertFalse(marks)

    def test_duplicate_receipt_and_disordered_input(self):
        for seq in [
            with_edit() + [(4, "cancel_ack", {"id": 1})],
            [edit(1, 0), edit(3, 2)],
            [edit(1, 0), edit(2, -2)],
        ]:
            with self.assertRaises(ValueError):
                inspect(seq)
