import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from desktop_documents import NAMES, packet, tasks
from desktop_documents_check import book, location, proof


class DocumentInputs(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.work = Path(d.name)
        self.pages, self.files, self.focus, self.chosen = packet("ensayo")
        (_, self.pdf, _), (_, self.zip, _) = tasks("ensayo")

    def fill(self, data):
        for name, v in data.items():
            (self.work / name).write_bytes(v if isinstance(v, bytes) else v.encode())

    def check(self):
        return location(self.work, self.zip, self.chosen, self.files[self.chosen])[
            "correct"
        ]

    def test_archive(self):
        self.fill(self.zip)
        self.assertFalse(self.check())
        self.fill({self.chosen: self.files[self.chosen]})
        self.assertTrue(self.check())
        self.fill({"other": "x"})
        self.assertFalse(self.check())

    def test_alter_input(self):
        self.fill(self.zip)
        self.fill({self.chosen: self.files[self.chosen]})
        self.fill({"Lote.zip": b""})
        self.assertFalse(self.check())

    def test_screens_and_events_are_bound(self):
        for app in ("booklet", "bundle"):
            p = self.work / app
            p.mkdir()
            for file in ("initial.png", "final.png", "events.jsonl"):
                (p / file).write_text(app + file)
        before = proof(self.work)
        self.assertEqual(len(before), 6)
        (self.work / "booklet" / "final.png").write_text("different")
        self.assertNotEqual(before, proof(self.work))

    def test_link(self):
        self.fill(self.zip)
        (self.work / self.chosen).symlink_to("guia.txt")
        self.assertFalse(self.check())

    def test_doc(self):
        self.fill(self.pdf)
        reading = [self.focus, dict(self.pages)[self.focus]]
        for observed in (
            ["_", reading[1]],
            ["other", reading[1]],
            [self.focus, "_"],
            reading,
        ):
            self.assertEqual(
                book(self.work, self.pdf, self.pages, self.focus, observed)["correct"],
                observed == reading,
            )

    def test_scope(self):
        for key in NAMES:
            pages, entries, focus, selected = packet(key)
            self.assertNotEqual(focus, pages[0][0])
            self.assertEqual(len({t for t, _ in pages}), 6)
            self.assertIn(selected, entries)
            for app, data, goal in tasks(key):
                for _, number in pages:
                    self.assertNotIn(number, goal)
                if app == "bundle":
                    with ZipFile(io.BytesIO(data["Lote.zip"])) as source:
                        self.assertEqual(
                            {k: source.read(k).decode() for k in source.namelist()},
                            entries,
                        )
                        self.assertTrue(
                            all(
                                "/" not in name and name.endswith(".txt")
                                for name in source.namelist()
                            )
                        )
