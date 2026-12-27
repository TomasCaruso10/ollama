import json
import threading
import unittest
from unittest.mock import patch

import interrupt


class InFlight(unittest.TestCase):
    def test_discard_continuation_after_new_prompt(self):
        posted = []
        replacement = threading.Event()

        def evaluate(port, data):
            self.assertEqual(data["previous"], [])
            if data["Prompt"] == "new":
                replacement.set()
                return {"token": 3, "message": "", "eos": True}
            return {"token": 9, "message": "old", "eos": False}

        class Late:
            status = 200

            def request(self, method, url, data, headers):
                posted.append(json.loads(data))

            def getresponse(self):
                if not replacement.wait(3):
                    raise AssertionError("replacement did not start")
                return self

            def read(self):
                return b'{"token":3,"message":"old","eos":true}'

            def close(self):
                pass

        with (
            patch.object(interrupt, "eval_request", evaluate),
            patch.object(interrupt.http.client, "HTTPConnection", return_value=Late()),
        ):
            row = interrupt.switch(0, {"Prompt": "old"}, {"Prompt": "new"})
        self.assertEqual(posted, [{"Prompt": "old", "previous": [9]}])
        self.assertEqual(row["old"]["reason"], "cancelled")
        self.assertIsNone(row["old"]["text"])
        self.assertEqual(row["new"]["reason"], "stop")
        keys = [e[1] for e in row["events"]]
        self.assertLess(keys.index("old_sent"), keys.index("cancel"))
        self.assertLess(keys.index("new_send"), keys.index("old_reply"))


if __name__ == "__main__":
    unittest.main()
