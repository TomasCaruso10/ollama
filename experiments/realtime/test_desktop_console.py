import tempfile
import unittest
from pathlib import Path

from desktop_console import Feed


class ConsoleTest(unittest.TestCase):
    def test_partial_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            src = Feed(path)
            self.assertEqual(list(src.read()), [])
            f = path / "events.jsonl"
            f.write_text('[1,"a",{}]\n[2,"b"')
            self.assertEqual(list(src.read()), [[1, "a", {}]])
            with f.open("a") as handle:
                handle.write(",{}]\n")
            self.assertEqual(list(src.read()), [[2, "b", {}]])
            self.assertEqual(list(src.read()), [])
            with self.assertRaises(ValueError):
                src.image("../not-a-hash")
