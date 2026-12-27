import hashlib
import io
import unittest

from PIL import Image

from desktop_repeats import stretches


def image(color):
    output = io.BytesIO()
    Image.new("RGB", (120, 100), color).save(output, "JPEG")
    b = output.getvalue()
    return hashlib.sha256(b).hexdigest(), b


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.a, one = image("red")
        self.b, two = image("blue")
        self.read = {self.a: one, self.b: two}.__getitem__

    def ops(self, k, sha, x=23, seq=1, end="executed"):
        return [
            (k, "frame", {"idx": k, "sha": sha}),
            (k, "result", {"id": k, "idx": k, "sha": sha}),
            (k, "execute", {"id": k, "op": "CLICK", "args": [x, 55]}),
            (k, end, {"id": k, "seq": seq, "physical_events": 2}),
        ]

    def test_no_claim_of_stability_after_different_action_or_image(self):
        audit = stretches(
            self.ops(1, self.a)
            + self.ops(2, self.a)
            + self.ops(3, self.b)
            + self.ops(4, self.b, x=19),
            self.read,
        )
        self.assertEqual(
            audit["counts"],
            {
                "physical": 4,
                "pairs": 3,
                "same_event": 2,
                "same_jpeg": 1,
                "same_event_small_delta": 1,
                "longest": 3,
            },
        )
        self.assertEqual(audit["adjacent"][-1]["delta"], 12000)

    def test_no_spanning_a_change_or_interruption(self):
        for item in (
            [(3, "input", {})],
            self.ops(3, self.a, end="interrupted"),
            [(3, "goal", {})],
        ):
            counts = stretches(
                self.ops(2, self.a) + item + self.ops(4, self.a), self.read
            )["counts"]
            self.assertEqual(counts, {"physical": 2, "longest": 1})
        self.assertNotIn(
            "pairs",
            stretches(self.ops(1, self.b) + self.ops(2, self.b, seq=2), self.read)[
                "counts"
            ],
        )

    def test_discarded_result_is_not_a_gesture(self):
        self.assertEqual(stretches(self.ops(1, self.a)[:2], self.read)["counts"], {})

    def test_rejects_foreign_image(self):
        with self.assertRaises((ValueError, AssertionError, RuntimeError)):
            stretches(self.ops(1, self.a) * 2, lambda key: b"changed")
