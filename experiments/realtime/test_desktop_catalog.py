import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_catalog import digest, last_event, scan


class IndexTest(unittest.TestCase):
    def test_end_required(self):
        self.assertEqual(last_event(b""), "empty")
        self.assertEqual(last_event(b'[1,"end"'), "truncated")
        self.assertEqual(last_event(b'[1,"seen",{}]\n'), "open")
        self.assertEqual(last_event(b'[1,"end",{}]\n'), "end")

    def test_ambiguous_excluded(self):
        raw = b'[0,"goal",{}]\n[1,"end",{}]\n'
        entry = {
            "hash": digest(raw),
            "totals": {"ack": 30, "sent": 30, "after_cancel": 0},
            "file_check": True,
            "closed": "done",
            "active_s": 1,
        }
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for t in ("xmasTmp", "xmasEarly"):
                folder = base / t / "note"
                folder.mkdir(parents=True)
                (folder / "events.jsonl").write_bytes(raw)
            (base / "xmasTmp" / "backend.json").write_text("{}")
            with patch("desktop_catalog.audit_case", return_value=entry):
                data = scan(base)
                self.assertEqual(30, data["verified_totals"]["sent"])
                self.assertEqual({"verified": 1, "unattributed": 1}, data["sessions"])
            with patch("desktop_catalog.audit_case", side_effect=KeyError("seq")):
                data = scan(base)
                self.assertEqual({"rejected": 2}, data["sessions"])
                self.assertNotIn("sent", data["verified_totals"])
            with patch(
                "desktop_catalog.audit_case",
                return_value={
                    **entry,
                    "totals": {**entry["totals"], "after_cancel": 1},
                },
            ):
                self.assertEqual({"rejected": 2}, scan(base)["sessions"])

    def test_no_images_or_text_in_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            trial = base / "xmasTrial" / "item"
            trial.mkdir(parents=True)
            (trial / "events.jsonl").write_text('[0,"goal",{"goal":"hide text"}]\n')
            (trial / "initial.png").write_bytes(b"hide pixels")
            rows = scan(base)
            self.assertNotIn("hide", str(rows))
            self.assertEqual(1, rows["sessions"]["incomplete"])
