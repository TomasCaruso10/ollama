import tempfile
import unittest
from pathlib import Path

from desktop_field import TASKS, freeze, plan
from desktop_field_check import EXPECT, LOCK, state


class FieldTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.work = self.home / "work"
        self.work.mkdir()

    def test_no_answer_in_request(self):
        for suite, want in LOCK.items():
            self.assertEqual(want, freeze(suite))
            fixtures = plan(suite)
            self.assertEqual(list(fixtures), list(TASKS))
            ticket, filename, _other, number, north, south, letter = EXPECT[suite]
            for task, value in [
                ("ticket", ticket),
                ("parcel", filename),
                ("total", number),
                ("rows", north),
                ("rows", south),
                ("sign", letter),
            ]:
                self.assertNotIn(value, TASKS[task])

    def test_movement(self):
        folder = self.work / "Entrada"
        folder.mkdir()
        (self.work / "ruta.txt").write_text("Una hoja\n")
        (self.work / "mapa.txt").write_text("Dos hojas\n")
        (folder / "mapa.txt").write_text("Dos hojas\n")

        def grade():
            return state(self.home, "river", "parcel", {})["pass"]

        self.assertFalse(grade())
        (self.work / "mapa.txt").unlink()
        self.assertTrue(grade())
        (self.work / "ruta.txt").write_text("X")
        self.assertFalse(grade())

    def test_reference_and_confirmation(self):
        note = self.home / "Referencia.txt"
        note.write_text(plan("river")["rows"][2])
        data = {"cells": ["53", "26"], "confirmed": True}

        def grade(obj):
            return state(self.home, "river", "rows", obj)["pass"]

        self.assertTrue(grade(data))
        self.assertFalse(grade(data | {"confirmed": False}))
        self.assertFalse(grade(data | {"cells": ["26", "53"]}))
        note.write_text("Cambiada")
        self.assertFalse(grade(data))

    def test_text(self):
        doc = self.work / "note.txt"
        doc.write_text("4286\n")
        self.assertTrue(state(self.home, "river", "ticket", {})["pass"])
        doc.write_text("4286  ")
        self.assertFalse(state(self.home, "river", "ticket", {})["pass"])
        (self.home / "Referencia.txt").write_text(plan("river")["sign"][2])
        doc.write_text("Guia 405 | Sur | lote 52\n")
        self.assertTrue(state(self.home, "river", "sign", {})["pass"])
        doc.write_text("Sur")
        self.assertFalse(state(self.home, "river", "sign", {})["pass"])
