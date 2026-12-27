import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from desktop_alternate import Alternate, query, read_stream


class ReferenceTest(unittest.TestCase):
    def boot(self):
        model = Alternate.__new__(Alternate)
        model.bin = Path("/not-an-executable")
        model.model = Path("/not-a-model")
        model.stack = contextlib.ExitStack()
        model.reset_needed = True
        self.addCleanup(model.close)
        return model

    def test_retire_before_launch(self):
        model = self.boot()
        with patch("desktop_alternate.subprocess.Popen") as launch:
            out = model.run({}, "", lambda: False, self.fail)
            launch.assert_not_called()
            self.assertEqual({"reason": "cancelled", "text": None}, out)

    def test_retire_during_setup(self):
        for stage in ("health", "omni_init", "prefill"):
            with self.subTest(stage=stage):
                model = self.boot()
                calls = []

                def op(port, endpoint, *args, calls=calls, **kw):
                    calls.append(endpoint.split("/")[-1])
                    return {"status": "ok", "success": True}

                with (
                    patch("desktop_alternate.subprocess.Popen") as proc,
                    patch("desktop_alternate.call", op),
                    patch("builtins.print"),
                ):
                    proc.return_value.poll.return_value = None
                    out = model.run(
                        {},
                        "",
                        lambda step=stage, seen=calls: step not in seen,
                        self.fail,
                    )
                    self.assertIsNone(out["text"])
                    self.assertEqual("cancelled", out["reason"])
                    self.assertEqual(stage, calls[-1])
                    self.assertTrue(model.reset_needed)
                    model.close()
                    proc.return_value.terminate.assert_called_once()
                    self.assertFalse(model.directory.exists())

    def test_retire_after_text(self):
        model = self.boot()
        model.reset_needed = False
        model.round = 0
        model.prefill = Mock()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("desktop_alternate.http.client.HTTPConnection") as conn,
        ):
            model.directory = Path(tmp)
            q = {"size": [1, 1], "goal": "hola", "past": []}
            out = model.run(q, "YQ==", lambda: model.prefill.call_count < 2, self.fail)
            conn.assert_not_called()
            self.assertEqual("cancelled", out["reason"])
            self.assertTrue(model.reset_needed)

    def test_sse(self):
        events = []
        result = read_stream(
            [
                b'data: {"content":"TYPE "}',
                b"",
                b'data: {"content":"17"}',
                b"data: [DONE]",
            ],
            lambda: True,
            events.append,
        )
        self.assertEqual(result, {"reason": "stop", "text": "TYPE 17"})
        self.assertEqual(events, [{"delta": 5}, {"delta": 2}])
        with self.assertRaises(EOFError):
            read_stream([b'data: {"content":"KEY "}'], lambda: True, events.append)
        self.assertIsNone(
            read_stream([b'data: {"content":"KEY "}'], lambda: False, events.append)[
                "text"
            ]
        )

    def test_messages_do_not_rewrite(self):
        q = {
            "size": [800, 600],
            "goal": "Mové esto",
            "past": ["TYPE 9"],
            "partial": [{"sent": "Me"}],
        }
        self.assertIn("Mové esto", query(q))
        self.assertIn("TYPE 9", query(q))
        self.assertIn('"Me"', query(q))
