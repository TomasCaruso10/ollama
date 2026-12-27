import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import desktop_recovery_once as once


class OneOrder(unittest.TestCase):
    def test_exactly_one_plain_request(self):
        obj = {"goal": "Leé la nota.", "note": "Número: 12\nFin\n"}
        self.assertEqual(once.parse(json.dumps(obj)), obj)
        for bad in (
            '{"note":"a","goal":"x","goal":"y"}',
            "[]",
            "null",
            "7",
            '[["goal","a"],["note","b"]]',
            json.dumps(obj | {"path": "/tmp/demo"}),
            json.dumps(obj | {"goal": 12}),
            json.dumps(obj | {"goal": "one\ntwo"}),
            json.dumps(obj | {"note": "   "}),
            json.dumps(obj | {"note": {"goal": "a", "note": "b"}}),
            json.dumps(obj | {"note": "c" * 513}),
            json.dumps(obj | {"note": "<|end|>"}),
            json.dumps(obj | {"goal": "x" * 1025}),
            json.dumps(obj) * 2,
        ):
            with self.subTest(bad=bad[:30]), self.assertRaises(ValueError):
                once.parse(bad)

    def test_addresses_and_path(self):
        for ip in ("0.0.0.0", "8.8.8.8", "255.255.255.255", "localhost", "::1"):
            with self.assertRaises(ValueError):
                once.address(ip)
        self.assertEqual(once.address("127.0.0.1"), "127.0.0.1")
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(once, "ROOT", Path(d) / "trial"),
        ):
            for key in ("", "..", "/tmp/example", "a/b", ".test", "x" * 41):
                with self.assertRaises(ValueError):
                    once.destination(key)
            loc = once.destination("Pedido7")
            self.assertEqual(loc, Path(d) / "trial/Pedido7")
            loc.mkdir(parents=True)
            prior = loc / "example"
            prior.write_text("previous")
            with self.assertRaises(FileExistsError):
                once.run(
                    loc, "127.0.0.1", "127.0.0.1", "mesa", {"goal": "hi", "note": "n"}
                )
            self.assertEqual(prior.read_text(), "previous")
            (loc.parent / "Enlace").symlink_to(loc)
            with self.assertRaises(ValueError):
                once.destination("Enlace")

    def test_saved_state_checks_files_and_empty_folders(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / "home"
            work = home / "work"
            work.mkdir(parents=True)
            (home / "Referencia.txt").write_text("one")
            first = once.saved_state(home)
            (work / "Demo").mkdir()
            self.assertNotEqual(first, once.saved_state(home))
            second = once.saved_state(home)
            (home / "Referencia.txt").write_text("two")
            self.assertNotEqual(second, once.saved_state(home))
            link = work / "Link"
            link.symlink_to(Path(d))
            with self.assertRaises(ValueError):
                once.saved_state(home)

    def test_backend_mismatch_stops_before_application(self):
        for field in ("binary", "mode", "backend", "event"):
            lab = Mock()
            lab.get.return_value = once.READY | {field: "unknown"}
            with self.assertRaises(ValueError):
                once.operate(lab, "mesa", {"goal": "hi", "note": "n"})
            lab.trial.assert_not_called()

    def test_screen_content_is_not_appended_to_user_instruction(self):
        for layout in once.LAYOUTS:
            lab = Mock()
            lab.get.side_effect = [once.READY, {}]
            lab.recv.is_alive.return_value = False
            data = {"goal": "Compare.", "note": "External value\n"}
            once.operate(lab, layout, data)
            lab.trial.assert_called_once()
            args, kw = lab.trial.call_args
            self.assertTrue(lab.orient and lab.reflect and lab.reread and lab.feed)
            self.assertEqual(args[3], data["goal"])
            self.assertEqual(kw, {"reference": data["note"], "announce_focus": True})
            self.assertEqual(
                args[0], "practiceright" if layout == "espejo" else "practiceleft"
            )
            lab.out.send.assert_called_once_with("end")
            lab.out.close.assert_called_once()
