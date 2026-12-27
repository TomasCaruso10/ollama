import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from desktop_allowance import compare
from desktop_node import split_allowance
from desktop_prefix import signature
from desktop_reactive import turn_payload
from desktop_run import Lab


class LimitTest(unittest.TestCase):
    def test_runner_features(self):
        for name in (
            "reason-minimal-cap64",
            "reason-cap32",
            "journal2-anchor-minimal-cap128",
        ):
            with (
                self.subTest(mode=name),
                tempfile.TemporaryDirectory() as tmp,
                patch("builtins.print"),
            ):
                lab = Lab.__new__(Lab)
                lab.path = Path(tmp)
                lab.get = Mock(side_effect=[{"mode": name}, {}])
                lab.out = Mock()
                lab.recv = Mock()
                lab.recv.is_alive.return_value = False
                lab.run([])
                self.assertTrue(lab.native_revision)
                self.assertTrue(lab.feed)
                self.assertIn(name, (lab.path / "backend.json").read_text())

    def setUp(self):
        self.query = {
            "size": [640, 480],
            "goal": "Respuesta libre",
            "past": ["KEY CTRL+A"],
        }
        sha = hashlib.sha256(b"a").hexdigest()
        self.input = {"pool": {sha: "YQ=="}, "queries": [[sha, self.query]]}
        self.row = [
            1,
            sha,
            signature(turn_payload(self.query, "low")),
            42,
            3,
            91,
            "eos",
            "TYPE Exacto",
            1100,
            0,
            False,
        ]
        self.alt = self.row[:7] + ["PRESS Enter", 600, 64, True]
        self.runs = {"first": {"data": [self.row]}, "second": {"data": [self.alt]}}

    def test_identity(self):
        standard = turn_payload(self.query, "low")
        capped = turn_payload(self.query, "low", allowance=64)
        self.assertEqual(capped, dict(standard, allowance=64, measure=True))
        self.assertEqual(signature(standard), signature(capped))
        self.assertEqual(
            ("journal2-anchor", 64), split_allowance("journal2-anchor-cap64")
        )
        self.assertEqual(("reason", 0), split_allowance("reason"))
        for mode in (
            "reason-cap0",
            "reason-cap064",
            "reason-cap8-extra",
            "reason-none-cap16",
            "reserve-cap128",
            "journal2-cap465",
        ):
            with self.assertRaises(ValueError):
                split_allowance(mode)
        for n in (True, None, 7, -1, 512):
            with self.assertRaises(ValueError):
                turn_payload(self.query, "low", allowance=n)

    def test_untouched(self):
        summary = compare(self.input, "low", self.runs)
        self.assertEqual(1, summary["first"]["syntax"])
        self.assertEqual(0, summary["second"]["syntax"])
        self.assertEqual(0, summary["second"]["same_literal_eos"])
        self.assertEqual(500, summary["second"]["median_pair_saving_ms"])
        self.assertEqual("PRESS Enter", self.alt[7])
        self.alt[6:8] = ["length", None]
        self.assertEqual(0, compare(self.input, "low", self.runs)["second"]["closed"])

    def test_tamper(self):
        for j, bad in (
            (0, 3),
            (1, "other"),
            (2, "prompt"),
            (3, 43),
            (4, 42),
            (5, 513),
            (8, float("nan")),
            (9, 0),
        ):
            row = self.alt.copy()
            row[j] = bad
            with self.assertRaises((ValueError, AssertionError)):
                compare(self.input, "low", dict(self.runs, second={"data": [row]}))
        with self.assertRaises(ValueError):
            compare(self.input, "low", dict(self.runs, second={"data": []}))
