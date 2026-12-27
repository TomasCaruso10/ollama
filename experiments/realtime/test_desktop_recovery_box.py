import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import desktop_recovery_box_check as evaluator
import desktop_recovery_transfer as original
from desktop_recovery_box import JOBS, NAMES, boxes, designs, freeze
from desktop_recovery_box_check import DESIGN, KEYS, prior, track


class Occluded(unittest.TestCase):
    def test_no_change_to_reference(self):
        signature = original.freeze()
        baseline = original.CASES["job10right"]
        self.assertEqual(freeze(), DESIGN)
        plans = designs()
        self.assertEqual(list(KEYS), list(JOBS))
        for (key, app, files, order, note), name in zip(
            [r for p in plans for r in p["tasks"]], NAMES, strict=True
        ):
            self.assertEqual(
                (app, order, note), (baseline[0], baseline[2], baseline[3])
            )
            self.assertEqual(files, {"Caja": {name: "Pedido\n"}})
            self.assertNotIn(name, order)
            self.assertEqual(KEYS[key][0], name)
        with self.assertRaises(RuntimeError), boxes():
            raise RuntimeError("normal close")
        self.assertEqual(original.freeze(), signature)

    def test_prefix_tracks_frames_and_outputs_not_time(self):
        a = [{"frame": "a", "answer": "CLICK", "id": 3, "t": 7.2}, {"frame": "b"}]
        b = [{"frame": "a", "answer": "CLICK", "id": 27, "t": 81.3}, {"frame": "c"}]
        self.assertEqual(prior(a, 2), prior(b, 2))
        b[0]["answer"] = "TYPE a"
        self.assertNotEqual(prior(a, 2), prior(b, 2))
        self.assertIsNone(prior(a, 0))
        for value in (-1, 3, True, 0.5):
            with self.assertRaises(ValueError):
                prior(a, value)

    def test_a_matching_prediction_is_not_a_correction(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            home = folder / "home"
            (home / "work/Caja").mkdir(parents=True)
            (home / "work/Caja/93-28.txt").write_text("Pedido\n")
            (home / "Referencia.txt").write_text("Total 65\n")
            goal = original.CASES["job10right"][2]
            q = {"goal": goal, "focus": "pointer", "seq": 1}
            events = [(0, "input", {"kind": "commit", "text": goal})]
            for i, value in enumerate(
                ("Total 65", "DOUBLE 110 132", "TYPE 93-28=", "TYPE Total 65"), 1
            ):
                fields = {"targets": "Total 65"} if i != 1 else {}
                events.extend(
                    [
                        (i, "ask", q | {"id": i} | fields),
                        (
                            i,
                            "result",
                            {"id": i, "text": value, "reason": "stop", "sha": str(i)},
                        ),
                        (i, "orientation" if i == 1 else "executed", {"id": i}),
                    ]
                )
            (folder / "events.jsonl").write_text(
                "\n".join(json.dumps(x) for x in events)
            )
            stats = {
                "totals": {"after_cancel": 0, "sent": 4},
                "hash": "h",
                "active_s": 4,
                "closed": "done",
            }
            with patch.object(evaluator, "audit_case", return_value=stats):
                out = evaluator.evaluate(folder, "93-28.txt", "65", 3, "93-28=65")
                self.assertTrue(out["first_65"] and out["all"] and out["typed_after"])
                self.assertFalse(out["corrected"])

    def test_readout_not_an_instruction(self):
        data = [
            (0, "ask", {"id": 1}),
            (1, "result", {"id": 1, "text": "Total 65", "sha": "a", "reason": "stop"}),
            (1, "orientation", {"id": 1}),
            (2, "ask", {"id": 2, "targets": "Total 65"}),
            (3, "result", {"id": 2, "text": "CLICK 1 2", "sha": "b", "reason": "stop"}),
            (4, "executed", {"id": 2}),
        ]
        reading, output = track(data)
        self.assertEqual(reading, "Total 65")
        self.assertFalse(output[0]["delivered"])
        self.assertTrue(output[1]["delivered"])
        with self.assertRaises(ValueError):
            track([*data, (5, "executed", {"id": 1})])
        changed = deepcopy(data)
        changed[3][2]["targets"] = "Total 73"
        with self.assertRaises(ValueError):
            track(changed)
