"""Preparation and offline evidence. These tests never send keyboard or mouse events."""

import tempfile
import unittest
from pathlib import Path

from desktop_tandem import CARDS, CASES, TRANSFER
from desktop_tandem_check import EXPECTED, matches


class CounterTest(unittest.TestCase):
    def test_unhinted_tasks(self):
        self.assertEqual(4, len(CARDS))
        for name, (text, hidden) in CARDS.items():
            self.assertEqual(CASES[name + "left"], CASES[name + "right"])
            app, files, goal, ref = CASES[name + "left"]
            self.assertEqual("counter", app)
            self.assertNotIn(text.split(".")[0], goal + ref)
            self.assertNotIn(EXPECTED[name + "left"], goal + ref)
            self.assertEqual(EXPECTED[name + "left"], EXPECTED[name + "right"])
            self.assertIn(text, files["Caja"] if hidden else files)
            self.assertEqual("Caja" in goal, hidden)
        self.assertEqual(CASES["cartleft"][2:], CASES["cartonright"][2:])
        self.assertNotEqual(EXPECTED["cartleft"], EXPECTED["cartonright"])

    def test_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            spec = {"Caja": {"item.txt": "Dato\n"}}
            folder = base / "Caja"
            file = folder / "item.txt"
            folder.mkdir()
            self.assertFalse(matches(base, spec))
            file.write_text("Dato\n")
            self.assertTrue(matches(base, spec))
            file.write_text("Dato.\n")
            self.assertFalse(matches(base, spec))
            file.write_text("Dato\n")
            (base / "extra").touch()
            self.assertFalse(matches(base, spec))
            alias = base / "alias"
            alias.symlink_to(folder)
            self.assertFalse(matches(alias, spec["Caja"]))
            self.assertFalse(
                matches(base, {**spec, "extra": "", "alias": spec["Caja"]})
            )

    def test_handoff_series_blinding(self):
        self.assertEqual(len(TRANSFER), 8)
        self.assertFalse(CARDS.keys() & TRANSFER.keys())
        self.assertEqual(sum(inside for _, inside in TRANSFER.values()), 4)
        for stem, (name, inside) in TRANSFER.items():
            left, right = stem + "left", stem + "right"
            self.assertEqual(CASES[left], CASES[right])
            _, source, goal, note = CASES[right]
            self.assertEqual(goal, CASES[("cart" if inside else "bill") + "left"][2])
            self.assertFalse(any(ch.isdigit() for ch in goal + note))
            self.assertIn(name, source["Caja"] if inside else source)
            nums = name.removesuffix(".txt")
            a, b = map(int, nums.replace("-", "+").split("+"))
            for case in (left, right):
                self.assertEqual(EXPECTED[case], str(a - b if "-" in nums else a + b))
