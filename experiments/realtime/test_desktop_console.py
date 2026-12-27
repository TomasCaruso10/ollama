"""Test with an isolated display only. No global input or existing X server."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from desktop_console import Feed, Panel, revision


class ConsoleTest(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("JARVIS_NESTED_DISPLAY") == "1", "requires disposable Xvfb"
    )
    def test_local_pointer_latch(self):
        import tkinter as tk

        with tempfile.TemporaryDirectory() as d:
            root = tk.Tk()
            self.addCleanup(root.destroy)
            out = []
            ui = Panel(
                root,
                "text",
                Path(d),
                lambda s: out.append(json.loads(s)),
                pointer_pause=True,
            )
            root.update()
            ui.toggle(True)
            ui.value.set("Nota retenida")
            ui.commit()
            initial = list(out)
            self.assertTrue(ui.pointer_armed)
            for i in range(8):
                ui.entry.event_generate("<Motion>", x=20 + i, y=11)
                ui.view.create_line(i, i, 80, 90, fill="black")
                root.update()
            self.assertEqual(initial, out)
            for i in range(20):
                ui.view.event_generate("<Motion>", x=20 + i, y=11)
                root.update()
            self.assertFalse(ui.pointer_armed)
            self.assertEqual(initial + [{"kind": "draft", "text": ""}], out)
            self.assertEqual(ui.value.get(), "Nota retenida")
            self.assertIn("puntero", ui.state["text"])
            self.assertIsNone(ui.draft_timer)
            ui.commit()
            ui.view.event_generate("<ButtonPress-1>", x=231, y=175)
            ui.view.event_generate("<ButtonRelease-1>", x=231, y=175)
            root.update()
            self.assertEqual(
                out[-2:],
                [
                    {"kind": "commit", "text": "Nota retenida"},
                    {"kind": "draft", "text": ""},
                ],
            )
            ui.commit()
            ui.value.set("Nuevo texto")
            before = list(out)
            ui.view.event_generate("<Motion>", x=207, y=175)
            root.update()
            self.assertEqual(before, out)
            self.assertFalse(ui.pointer_armed)
            ui.commit()
            ui.toggle(False)
            ui.view.event_generate("<Motion>", x=20, y=60)
            root.update()
            self.assertFalse(ui.pointer_armed)
            self.assertEqual(out[-1], {"kind": "commit", "text": "Nuevo texto"})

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

    def test_input(self):
        for k in ("draft", "commit"):
            self.assertEqual(json.loads(revision(k, "café"))["text"], "café")
        for k, v in [("draft", "x" * 2049), ("commit", "   "), ("edit", "a")]:
            with self.assertRaises(ValueError):
                revision(k, v)

    @unittest.skipUnless(
        os.environ.get("JARVIS_NESTED_DISPLAY") == "1", "requires disposable Xvfb"
    )
    def test_console(self):
        import tkinter as tk

        root = tk.Tk()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            out = []
            path = Path(d) / "live"
            path.mkdir()
            ui = Panel(root, "text", path.parent, lambda s: out.append(json.loads(s)))
            root.update()
            raw = io.BytesIO()
            Image.new("RGB", (800, 600), "white").save(raw, "JPEG")
            data = raw.getvalue()
            sha = hashlib.sha256(data).hexdigest()
            (path / (sha + ".jpg")).write_bytes(data)
            (path / "events.jsonl").write_text(
                json.dumps([1, "frame", {"sha": sha}]) + "\n"
            )
            ui.refresh()
            root.update()
            self.assertTrue(ui.ready)
            self.assertLessEqual(root.winfo_width(), 1200)
            self.assertLessEqual(root.winfo_height(), 800)
            ui.value.set("UNO")
            ui.value.set("UNO DOS")
            ui.commit()
            ui.view.event_generate("<Motion>", x=5, y=10)
            self.assertFalse(ui.pointer_armed)
            ui.pause()
            ui.value.set("TRES")
            ui.commit()
            root.update()
            self.assertEqual(
                [q["kind"] for q in out], ["draft", "commit", "draft", "commit"]
            )
            self.assertEqual(
                [q["text"] for q in out if q["kind"] == "commit"], ["UNO DOS", "TRES"]
            )
            self.assertIsNone(ui.draft_timer)
            self.assertEqual(ui.screen.width(), 800)
            self.assertEqual(ui.screen.height(), 600)
            ui.value.set("Cuatro")
            ui.value.set("Cinco")
            self.assertIsNotNone(ui.draft_timer)
            ui.halt.invoke()
            root.update()
            self.assertIsNone(ui.draft_timer)
            self.assertEqual(out[-1], {"kind": "draft", "text": ""})
            self.assertEqual(ui.value.get(), "Cinco")
            with (path / "events.jsonl").open("a") as f:
                for event, body in [
                    ("result", {"reason": "stop", "text": "CLICK"}),
                    ("result", {"reason": "stop", "text": "TYPE Mesa"}),
                    ("execute", {"op": "TYPE", "id": 2}),
                    (
                        "interrupted",
                        {"id": 2, "physical_events": 1, "characters_sent": 1},
                    ),
                    ("result", {"reason": "stop", "text": "DONE"}),
                    ("execute", {"op": "DONE", "id": 3}),
                    ("executed", {"id": 3, "physical_events": 0}),
                ]:
                    print(json.dumps([2, event, body]), file=f)
            ui.refresh()
            self.assertEqual((ui.proposals, ui.physical, ui.actions), (3, 1, 1))
            self.assertIn("Corte · 1 carácter", ui.log["text"])
            self.assertEqual(ui.dispatched, {})
            self.assertEqual(ui.state["text"], "Frenado · sin borrador activo")
