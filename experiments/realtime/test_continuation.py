import unittest

from continuation import generate_ids, message_text


class IncrementalOutput(unittest.TestCase):
    def test_exact_ids(self):
        history = []

        def sample(request):
            history.append(request["previous"])
            i = len(history) - 1
            return {
                "token": [823, 14, 0][i],
                "eos": i == 2,
                "message": ["up", "up red", "up red"][i],
            }

        out = generate_ids(sample, {"Prompt": "raw"}, 4)
        self.assertEqual(history, [[], [823], [823, 14]])
        self.assertEqual(out["reason"], "stop")
        self.assertEqual(out["text"], "up red")

    def test_message_end_is_not_eos(self):
        def sample(request):
            ids = request["previous"]
            return {
                "eos": False,
                "token": len(ids) + 1,
                "message": ["down", "down, rojo ", "down, rojo <|end_message|>"][
                    len(ids)
                ],
            }

        out = generate_ids(sample, {}, 8)
        self.assertEqual(out["text"], "down, rojo ")
        self.assertEqual(len(out["steps"]), 3)

    def test_boundary_only(self):
        self.assertIsNone(message_text("down blue<|end_mess"))
        self.assertEqual(message_text("x<|content_model_end_sampling|>y"), "x")
        self.assertEqual(message_text("<|end_message|>"), "")
        self.assertEqual(
            message_text(" up red<|end_message|>z<|content_model_end_sampling|>"),
            " up red",
        )

    def test_limit_is_not_finished(self):
        out = generate_ids(
            lambda req: {"token": 1, "eos": False, "message": "up red"}, {}, 2
        )
        self.assertEqual(out["reason"], "length")
        self.assertIsNone(out["text"])

    def test_cancelled_when_enqueued(self):
        out = generate_ids(lambda req: self.fail("request sent"), {}, 2, lambda: False)
        self.assertEqual(out["reason"], "cancelled")
        self.assertIsNone(out["text"])

    def test_cancelled_during_last(self):
        running = True

        def sample(req):
            nonlocal running
            running = False
            return {"token": 9, "eos": True, "message": "ignored"}

        out = generate_ids(sample, {}, 2, lambda: running)
        self.assertEqual(out["reason"], "cancelled")
        self.assertIsNone(out["text"])
        self.assertEqual(len(out["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
