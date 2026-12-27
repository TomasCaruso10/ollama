import unittest

from desktop_handoff import public
from desktop_metrics import window_chunks


class PortableMetrics(unittest.TestCase):
    def setUp(self):
        self.q = {
            "id": 13,
            "idx": 89,
            "past": ["WAIT"],
            "receipt": 9,
            "seq": 4,
            "goal": "text",
            "size": [800, 600],
        }
        body = {
            "adapter": "mlx",
            "envelope": public(self.q, "a" * 64),
            "prior": 1,
            "receipt": 9,
            "baton": [[9, 80, "b" * 64]],
        }
        self.rows = [
            body | {"step": 0, "finish": ""},
            body
            | {
                "step": 1,
                "finish": "eos",
                "changes": [8],
                "window": [[8, "b" * 64], [9, "a" * 64]],
            },
        ]
        self.answer = {
            "steps": self.rows,
            "reason": "stop",
            "id": 13,
            "idx": 89,
            "sha": "a" * 64,
        }

    def test_local_domain(self):
        self.assertTrue(window_chunks(self.q, self.answer))

    def test_incomplete(self):
        self.answer["reason"] = "length"
        self.assertRaises(ValueError, window_chunks, self.q, self.answer)
        self.rows[-1]["finish"] = "length"
        self.assertTrue(window_chunks(self.q, self.answer))

    def test_wrong_source(self):
        self.rows[0]["envelope"] = "wrong"
        self.assertRaises(ValueError, window_chunks, self.q, self.answer)

    def test_foreign_ticket(self):
        self.rows[0]["ticket"] = 13
        self.assertRaises(ValueError, window_chunks, self.q, self.answer)

    def test_pixel_mismatch(self):
        self.rows[-1]["window"][1][1] = "c" * 64
        self.assertRaises(ValueError, window_chunks, self.q, self.answer)

    def test_stale_history(self):
        self.q["past"].append("DONE")
        self.assertRaises(ValueError, window_chunks, self.q, self.answer)
