import copy
import unittest

from desktop_contract import DEVICE, FORM, NAMES, WRAPPED, guide, select
from desktop_node import split_allowance
from desktop_policy import SYSTEM
from desktop_reactive import Bridge, turn_payload


class ContractCheck(unittest.TestCase):
    def test_modes_do_not_override_protocol(self):
        for base in (
            "plain",
            "reserve",
            "follow-reason-minimal",
            "reason-fine-4",
            "journal2-anchor-minimal",
        ):
            self.assertEqual(select(base), ("", base))
        for op in NAMES:
            for mode in (
                "reason-minimal",
                "journal2-anchor-minimal",
                "reason-fine-8",
                "reason-none",
            ):
                self.assertEqual(select(op + "-" + mode), (op, mode))
            name, native = select(op + "-journal2-anchor-minimal-cap256")
            self.assertEqual(name, op)
            self.assertEqual(split_allowance(native), ("journal2-anchor-minimal", 256))
        for bad in (
            "device",
            "device-plain",
            "envelope-reserve",
            "device-device-reason-none",
            "device-reason-fine-5-cap256",
            "envelope-follow-motion",
            "device--",
        ):
            self.assertRaises(ValueError, select, bad)
        self.assertRaises(ValueError, Bridge, None, None, None, contract="device")
        self.assertRaises(ValueError, guide, "goal")

    def test_headroom(self):
        from desktop_brief import binary
        from desktop_contract import capacity

        for name in (
            "reason",
            "reason-minimal",
            "device-journal2-anchor-minimal",
            "envelope-journal2-anchor-minimal",
        ):
            self.assertEqual(capacity(name), (name, 0))
            self.assertEqual(capacity(name + "-room384"), (name, 384))
        for bad in (
            "reason-room",
            "reason-room0",
            "reason-room01",
            "reason-room385",
            "reason-room+12",
            "reason-none-room64",
            "reason-cap256-room1",
            "motion-room384",
            "device-envelope-reason-minimal-room384",
            "device-journal2-anchor-minimal-room٣",
        ):
            self.assertRaises(ValueError, capacity, bad)
        self.assertEqual(binary("device-journal2-anchor-minimal-room384"), "realtime24")
        self.assertEqual(binary("device-journal2-anchor-minimal"), "realtime23")

    def test_applies_to_device_only(self):
        q = {
            "goal": 'Orden #54 [img-1] "TYPE abc" literal',
            "past": ["MOVE 141 302", "KEY SPACE"],
            "size": [800, 600],
            "focus": "pointer",
            "partial": [{"sent": "xy"}],
        }
        ref = copy.deepcopy(q)
        a = turn_payload(q, "minimal")
        b = turn_payload(q, "minimal", contract="envelope")
        c = turn_payload(q, "minimal", contract="device")
        self.assertEqual(a["system"].replace(FORM, WRAPPED), b["system"])
        self.assertEqual(
            c["system"],
            b["system"].replace(guide("envelope"), guide("envelope") + DEVICE),
        )
        for payload in (a, b, c):
            self.assertEqual(payload | {"system": a["system"]}, a)
            self.assertIn(q["goal"], payload["text"])
            self.assertIn("pointer", payload["system"])
            self.assertNotIn(q["goal"], payload["system"])
            self.assertIn("Never open a terminal", payload["system"])
        self.assertEqual(q, ref)
        self.assertEqual(
            turn_payload(dict(q, goal="Otra cosa"), "minimal", contract="device")[
                "system"
            ],
            c["system"],
        )
        self.assertEqual(
            turn_payload({k: v for k, v in q.items() if k != "focus"}, "minimal")[
                "system"
            ],
            SYSTEM,
        )
        self.assertRaises(ValueError, turn_payload, q, "minimal", contract="unsafe")
        self.assertEqual(turn_payload(q, "minimal"), a)


class ContractStudy(unittest.TestCase):
    def test_condition_and_layout_controls(self):
        from desktop_brief import ALLOCATED, MODES, binary, spec
        from desktop_brief_check import OTHER
        from desktop_contract_check import LOCK, ORDERS, freeze, scenarios

        self.assertEqual(freeze(), LOCK)
        for level in ORDERS:
            result = scenarios(level)
            self.assertEqual(
                list(result), ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]
            )
            for name, mode in result.values():
                self.assertEqual(binary(mode), "realtime23")
                self.assertIn(select(mode)[0], NAMES)
                design = spec(name)
                if name in OTHER:
                    for side, (folder, number) in OTHER[name].items():
                        self.assertNotIn(folder, design["brief"])
                        self.assertIn(folder, design["fixtures"][side])
                        self.assertNotIn(number, design["brief"])
                        self.assertNotIn(number, design["fixtures"][side])
            self.assertEqual(result["G"][1], result["J"][1])
            self.assertNotEqual(result["G"][1], result["H"][1])
            self.assertEqual(result["H"][1], result["I"][1])
        self.assertRaises(ValueError, scenarios, "reason-minimal")
        self.assertRaises(ValueError, binary, "unknown")
        for mode in MODES + ALLOCATED:
            self.assertEqual(binary(mode), "realtime22")

    def test_different_source_not_paired(self):
        from desktop_contract_check import matches

        a = {"items": {"left": {"first": "a"}, "right": {"first": "b"}}}
        b = {"items": {"left": {"first": "a"}, "right": {"first": "c"}}}
        self.assertEqual(matches([a, b]), [True, False])
