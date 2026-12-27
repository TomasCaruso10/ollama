import unittest

from admission import summarize


def decision(i, start, captured, bound, published, queue_us, elapsed):
    return [
        [start, "submit", i, [i - 1], 0],
        [captured, "frame", i, "sha"],
        [bound, "rx", bound, {"kind": "bind", "id": i, "idx": i}],
        [
            published,
            "rx",
            published,
            {
                "kind": "done",
                "id": i,
                "queue_us": queue_us,
                "eval_us": 200000,
                "elapsed": elapsed,
            },
        ],
        [published, "publish", i, 0, i],
    ]


class AdmissionTests(unittest.TestCase):
    def test_gap_is_not_age_and_cancelled_done_is_not_published(self):
        events = decision(1, 0, 0.5, 0.6, 1, 1000, 0.9)
        events.extend(
            [
                [1, "submit", 2, [1], 0],
                [2, "cancel", 2],
                [3, "rx", 3, {"kind": "done", "id": 2}],
            ]
        )
        events.extend(decision(3, 4, 9.5, 9.6, 10, 1000, 2))
        result = summarize(events)
        self.assertEqual(result["published"], 2)
        self.assertEqual(result["age_over_1s"], 0)
        self.assertIsNone(result["over_1s_queue_ms"])
        self.assertEqual(
            result["longest"],
            {
                "id": 3,
                "gap_s": 9,
                "before_submit_s": 3,
                "worker_s": 2,
                "outside_worker_s": 4,
                "age_s": 0.5,
            },
        )

    def test_separate_queue_from_late_bind_and_boundaries(self):
        events = decision(1, 0, 0.25, 0.3, 1.25, 600000, 1)
        events += decision(2, 1.25, 1.5, 1.6, 2.75, 850000, 1.4)
        events += decision(3, 2.75, 3, 4, 4.75, 500000, 1.25)
        result = summarize(events)
        self.assertEqual(result["age_over_1s"], 2)
        self.assertEqual(result["over_1s_queue_gt_500ms"], 1)
        self.assertEqual(result["over_1s_capture_to_bind_gt_500ms"], 1)
        self.assertEqual(result["over_1s_eval_gt_500ms"], 0)
        self.assertEqual(result["over_1s_queue_ms"], [675, 850])

    def test_missing_queue_is_not_zero(self):
        events = decision(1, 0, 0.5, 0.6, 1, 1000, 0.9)
        del events[-2][3]["queue_us"]
        with self.assertRaises(KeyError):
            summarize(events)

    def test_worker_components_cannot_exceed_worker_duration(self):
        with self.assertRaises(AssertionError):
            summarize(decision(1, 0, 0.5, 0.6, 1, 750000, 0.9))
