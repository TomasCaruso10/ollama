import base64
import unittest
from unittest.mock import patch

from desktop_policy import operator
from desktop_warm import image_prefix, warm
from direct import request


class WarmTest(unittest.TestCase):
    def test_exact_prefix(self):
        raw = b"binary\xff"
        p = image_prefix(raw)
        for goal in ["áéíóú", "control", "[img-0]", "🖥", "<|message_model|>"]:
            q = operator({"goal": goal, "size": [800, 600], "past": ["KEY Tab"]})
            live = request([base64.b64encode(raw).decode()], q)
            self.assertTrue(live["Prompt"].startswith(p["Prompt"] + q))
            self.assertEqual(live["Media"], p["Media"])
        self.assertEqual(set(p), {"prepare_only", "Prompt", "Media"})
        self.assertTrue(p["prepare_only"])
        self.assertNotIn("<|message_model|>", p["Prompt"])

    def test_no_draft_output(self):
        d = {"tokens": 187, "cached": 150, "hits": 0, "encoded": 1}
        with patch("desktop_warm.eval_request", return_value=d):
            self.assertEqual(warm(123, b"fake"), {"hit": False, "context": d})
        for fields in ({"token": 0}, {"message": ""}, {"cached": 190}, {"step": 0}):
            with (
                patch("desktop_warm.eval_request", return_value={**d, **fields}),
                self.assertRaises(ValueError),
            ):
                warm(123, b"fake")
