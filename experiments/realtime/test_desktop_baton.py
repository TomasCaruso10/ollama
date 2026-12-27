import base64
import hashlib
import unittest

from desktop_baton import Baton, evidence, with_baton
from desktop_chat import packet
from desktop_compatible import compatible_request
from desktop_handoff import Handoff


def jpeg(n):
    return base64.b64encode(bytes([n])).decode()


def turn(ticket, receipt=0, past=(), seq=1):
    return {
        "id": ticket,
        "idx": ticket * 2,
        "goal": "Prueba",
        "seq": seq,
        "receipt": receipt,
        "past": list(past),
        "size": [800, 600],
    }


class Basic:
    def __init__(self):
        self.delivered = []

    def run(self, q, jpeg, live, progress, *, prior_views=None):
        self.delivered.append((prior_views, jpeg))
        progress({"eval_count": 1})
        return {"reason": "stop", "text": "WAIT"}


class BatonTests(unittest.TestCase):
    def test_oldest_first_full_content(self):
        for policy, last in (("off", ()), ("recent", (2, 3)), ("anchor", (1, 3))):
            a, b = Basic(), Basic()
            hand = Handoff(
                with_baton(
                    {"ollama": a, "compatible": b}, "ollama", "compatible", 1, policy
                ),
                "ollama",
                "compatible",
                1,
            )
            stamps = []
            for n in range(1, 5):
                cmd = turn(n, n - 1, ["WAIT"] * (n - 1))
                self.assertEqual(
                    hand.run(cmd, jpeg(n), lambda: True, stamps.append)["text"], "WAIT"
                )
            self.assertEqual(a.delivered, [((), jpeg(1))])
            self.assertEqual(b.delivered[-1], (tuple(map(jpeg, last)), jpeg(4)))
            self.assertEqual([p[0] for p in stamps[-1]["baton"]], list(last))
            self.assertEqual(
                [s["adapter"] for s in stamps],
                ["ollama", "compatible", "compatible", "compatible"],
            )
            hand.reset_epoch()
            hand.run(turn(5), jpeg(5), lambda: True, stamps.append)
            self.assertEqual(a.delivered[-1], ((), jpeg(5)))

    def test_provider_wire_has_same_image_order(self):
        q = turn(3, 2, ["WAIT", "WAIT"])
        prior = (jpeg(1), jpeg(2))
        native = packet(q, jpeg(3), prior_views=prior)["messages"][-1]
        sse = compatible_request(q, jpeg(3), "model", prior_views=prior)["messages"][
            -1
        ]["content"]
        self.assertEqual(native["images"], list(map(jpeg, [1, 2, 3])))
        self.assertEqual(
            [i["image_url"]["url"].split(",")[1] for i in sse[:-1]], native["images"]
        )
        self.assertEqual(sse[-1]["text"], native["content"])
        self.assertEqual(packet(q, jpeg(3))["messages"][-1]["images"], [jpeg(3)])
        self.assertEqual(
            packet(q, jpeg(3), prior_views=())["messages"][-1]["content"],
            native["content"],
        )
        with self.assertRaises(ValueError):
            packet(q, jpeg(3), prior_views=prior * 2)

    def test_no_promotion_for_incomplete_or_old_proposal(self):
        j = Baton("recent")
        a, b = turn(1), turn(2)
        j.start(a)
        j.offer(a, jpeg(1), {"reason": "invalid", "text": "WAIT"})
        with self.assertRaises(ValueError):
            j.start(turn(2, 1, ["WAIT"]))
        self.assertFalse(j.start(b))
        j.offer(b, jpeg(2), {"reason": "stop", "text": "WAIT"})
        # Cancellation after decode: the next request does not confirm #2.
        c = turn(3)
        self.assertFalse(j.start(c))
        j.offer(c, jpeg(3), {"reason": "stop", "text": "WAIT"})
        with self.assertRaises(ValueError):
            j.start(turn(4, 2, ["WAIT"]))
        self.assertEqual(j.start(turn(4, 3, ["WAIT"]))[0].ticket, 3)
        with self.assertRaises(ValueError):
            j.offer(c, jpeg(3), {"reason": "stop", "text": "WAIT"})
        self.assertEqual(j.start(turn(5, 3, ["WAIT"]))[0].ticket, 3)

    def test_no_carry_between_goals(self):
        j = Baton("recent")
        a = turn(1)
        j.start(a)
        j.offer(a, jpeg(1), {"reason": "stop", "text": "WAIT"})
        for q in (
            turn(1),
            turn(2, 1, ["WAIT"], seq=3),
            turn(2, 0, ["WAIT"]),
            turn(2, 1, ["WAIT "]),
            {**turn(2), "goal": "otra"},
            {**turn(2), "size": [640, 480]},
        ):
            with self.assertRaises(ValueError):
                j.start(q)
        self.assertFalse(j.start(turn(2, 0, ["WAIT"], 3)))
        self.assertFalse(j.pending)

    def test_no_carry_if_cancelled_before_return(self):
        a, b = Basic(), Basic()
        adapter = with_baton(
            {"ollama": a, "compatible": b}, "ollama", "compatible", 1, "anchor"
        )["ollama"]
        control = iter((True, False))
        self.assertEqual(
            adapter.run(turn(1), jpeg(1), lambda: next(control), lambda row: None)[
                "reason"
            ],
            "cancelled",
        )
        self.assertFalse(adapter.journal.pending)

    def test_stamps_cannot_hide_an_extra_or_missing_image(self):
        digest = hashlib.sha256(bytes([1])).hexdigest()
        one, two = turn(1), turn(2, 1, ["WAIT"])
        second = {"baton": [[1, 2, digest]], "receipt": 1}
        rows = [
            (0, "frame", {"idx": 2, "sha": digest}),
            (1, "ask", one),
            (2, "executed", one),
            (3, "ask", two),
            (4, "result", {"id": 2, "reason": "stop", "steps": [second]}),
        ]
        self.assertEqual(evidence(rows, "recent"), {"stamped": 1, "earlier_views": 1})
        with self.assertRaises(ValueError):
            evidence(rows, "off")
        second["baton"][0][1] = 20
        with self.assertRaises(ValueError):
            evidence(rows, "recent")
        second["baton"].clear()
        with self.assertRaises(ValueError):
            evidence(rows, "recent")

    def test_reference_source_only(self):
        a, b = Basic(), Basic()
        ports = {"ollama": a, "reference": b}
        with self.assertRaises(ValueError):
            with_baton(ports, "reference", "ollama", 2, "anchor")
        with self.assertRaises(ValueError):
            with_baton(ports, "ollama", "reference", 1, "anchor")
        hand = Handoff(
            with_baton(ports, "reference", "ollama", 1, "anchor"),
            "reference",
            "ollama",
            1,
        )
        for n in (1, 2):
            hand.run(
                turn(n, n - 1, ["WAIT"] * (n - 1)),
                jpeg(n),
                lambda: True,
                lambda step: None,
            )
        self.assertIsNone(b.delivered[0][0])
        self.assertEqual(a.delivered[0], ((jpeg(1),), jpeg(2)))
