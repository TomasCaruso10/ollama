import json
import tempfile
import unittest
from pathlib import Path

from desktop_recovery_second import design
from desktop_recovery_segment import (
    assemble,
    bare,
    epoch,
    preserve,
    save,
    split_receipts,
)
from desktop_recovery_transfer import READY


def record(x, name, ticket):
    out = x / name
    out.mkdir()
    lines = [
        (0, "goal", {"cleared": [0, 0]}),
        (1, "frame", {"idx": 1}),
        (2, "ask", {"id": ticket, "idx": 1}),
        (3, "result", {"id": ticket}),
        (4, "end", {}),
    ]
    (out / "events.jsonl").write_text("".join(json.dumps(row) + "\n" for row in lines))
    return out


class Split(unittest.TestCase):
    def test_must_be_before_observation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "home").mkdir()
            (root / "guest.log").write_text("setup")
            self.assertIn("guest.log", bare(root))
            (root / "events.jsonl").touch()
            with self.assertRaises(ValueError):
                bare(root)

    def test_two_independent_epochs_no_forged_continuity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "test1"
            side = Path(folder) / "test1Part"
            spec = design()[0]
            for p in (root, side):
                p.mkdir()
                save(p / "backend.json", READY)
            save(root / "design.json", spec)
            save(side / "design.json", dict(spec, tasks=spec["tasks"][1:]))
            first = record(root, "job01", 1)
            second = record(side, "job02", 1)
            (root / "job02/home").mkdir(parents=True)
            (root / "job02/guest.log").write_text("setup")
            before = epoch(first)
            preserve(root, "sha", "start-test1 sha", "sha", "setup")
            with self.assertRaises(FileNotFoundError):
                assemble(root)
            marker = {
                "tag": "test1Part",
                "source": "sha",
                "protocol": "plan",
                "binary": "realtime25",
            }
            save(side.with_suffix(".client.json"), marker)
            proofs = assemble(root)
            self.assertEqual(proofs["first"], before)
            self.assertEqual(proofs, split_receipts(root, dict(marker, tag="test1")))
            self.assertFalse(second.exists())
            self.assertTrue((root / "job02/events.jsonl").is_file())
            (root.with_suffix(".startup") / "job02/guest.log").write_text("changed")
            with self.assertRaises(ValueError):
                split_receipts(root, dict(marker, tag="test1"))
