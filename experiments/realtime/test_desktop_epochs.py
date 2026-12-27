import unittest

from desktop_epoch import audit
from desktop_epochs import contiguous, limits


class TranscriptTest(unittest.TestCase):
    @staticmethod
    def sample(frame=0, job=0):
        return [
            (0, "goal", {"cleared": [frame, job]}),
            (0.1, "frame", {"idx": frame + 1}),
            (0.2, "ask", {"idx": frame + 1, "id": job + 1}),
            (0.3, "result", {"id": job + 1, "route": "mlx:next", "steps": [{}]}),
            (0.4, "executed", {"id": job + 1}),
            (0.5, "end", {}),
        ]

    def test_catalog(self):
        self.assertEqual(
            [2, 2], contiguous([limits(self.sample(1, 1)), limits(self.sample())])
        )
        with self.assertRaises(ValueError):
            contiguous([limits(self.sample(1, 2)), limits(self.sample())])

    def test_http_watermark(self):
        case = self.sample(8, 4)
        case[3][2]["route"] = "chat:external"
        self.assertEqual(limits(case, True)["last"], [9, 4])
        next_case = self.sample(9, 4)
        self.assertEqual(limits(next_case, True)["last"], [10, 5])

    def test_previous_context_not_reachable(self):
        for row in ({"memory": [[1, 1]]}, {"earlier": [8]}, {"changes": [7]}):
            case = self.sample(8, 3)
            case[3][2]["steps"] = [row]
            with self.assertRaises(ValueError):
                limits(case)

    def test_missing_proof(self):
        case = self.sample()
        del case[0][2]["cleared"]
        with self.assertRaises(ValueError):
            limits(case)
        with self.assertRaises(ValueError):
            audit({"attempts": [{}] * 4, "high": [16, 20], "acks": []})
