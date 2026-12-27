import io
import itertools
import json
import unittest

from desktop_input import TextInput
from desktop_textstream import TextStream, write


def event(id, n, k, text=None):
    item = {"event": k, "revision": n, "utterance": id}
    if text is not None:
        item["text"] = text
    return item


def records(items):
    return io.StringIO("".join(json.dumps(x) + "\n" for x in items))


def reply(items):
    target = io.StringIO()
    write(records(items), target)
    channel = TextInput()
    target.seek(0)
    channel.read(target)
    return [(r.kind, r.text) for r in channel.changes()]


class Ingress(unittest.TestCase):
    def test_dispatch_during_all_reorderings_and_cancellation(self):
        # Drive the live permission boundary, not just the list of accepted
        # messages. No X11: the recorder stands in for a single KeyPress.
        late = (
            event(1, 4, "final", "vieja"),
            event(1, 5, "cancel"),
            event(2, 0, "start"),
            event(2, 1, "partial", "du"),
            event(2, 2, "partial", "duda"),
            event(2, 3, "final", "nueva"),
            event(2, 4, "final", "nueva"),
            event(2, 5, "cancel"),
        )
        routes = approved = 0
        for order in itertools.permutations(late):
            routes += 1
            source = TextStream()
            channel = TextInput()
            channel.submit(*source.offer(event(1, 0, "start")))
            old = channel.submit(*source.offer(event(1, 1, "final", "vieja")))
            channel.submit(*source.offer(event(2, 0, "start")))
            revoked = False
            new = None
            sent = []
            for msg in order:
                if msg["utterance"] == 2 and msg["event"] == "cancel":
                    revoked = True
                update = source.offer(msg)
                if update is not None:
                    change = channel.submit(*update)
                    if change.kind == "commit":
                        self.assertIsNone(new)
                        self.assertFalse(revoked)
                        self.assertEqual(change.text, "nueva")
                        new = change.seq
                        approved += 1
                self.assertFalse(
                    channel.dispatch(
                        old.seq, lambda: True, lambda dst=sent: dst.append(1)
                    )
                )
                if new is not None:
                    count = len(sent)
                    ok = channel.dispatch(
                        new, lambda: True, lambda dst=sent: dst.append(2)
                    )
                    self.assertEqual(
                        (ok, len(sent) - count), (not revoked, int(not revoked))
                    )
                    self.assertFalse(
                        channel.dispatch(
                            new, lambda: False, lambda dst=sent: dst.append(1)
                        )
                    )
            self.assertNotIn(1, sent)
            if new is not None:
                self.assertFalse(channel.current(new))
        # Either of two valid final revisions may win before the same
        # utterance is cancelled. An earlier cancellation forbids both.
        self.assertEqual((routes, approved), (40320, 26880))

    def test_stream(self):
        r = reply(
            [
                event(1, 0, "start"),
                event(1, 4, "partial", "poné"),
                event(1, 6, "final", "poné uno"),
                event(3, 0, "start"),
                event(1, 8, "final", "no autorizada"),
                event(1, 9, "cancel"),
                event(3, 2, "partial", "orden de prueba"),
                event(3, 1, "partial", "anterior"),
                event(3, 0, "start"),
                event(3, 4, "final", "frase nueva"),
                event(3, 9, "partial", "no autorizada"),
                event(3, 11, "final", "repetida"),
            ]
        )
        self.assertEqual(
            r,
            [
                ("draft", ""),
                ("draft", "poné"),
                ("commit", "poné uno"),
                ("draft", ""),
                ("draft", "orden de prueba"),
                ("commit", "frase nueva"),
                ("stop", ""),
            ],
        )

    def test_every_arrival_order(self):
        # All permutations *after* the second start; no old final can win.
        for order in itertools.permutations(
            [
                event(2, 3, "final", "válida"),
                event(1, 5, "final", "no"),
                event(2, 2, "partial", "quizá"),
                event(1, 2, "partial", "no"),
                event(2, 3, "final", "válida"),
            ]
        ):
            r = reply([event(1, 0, "start"), event(2, 0, "start"), *order])
            self.assertEqual([x for x in r if x[0] == "commit"], [("commit", "válida")])
            self.assertEqual(r[-2:], [("commit", "válida"), ("stop", "")])

    def test_late_stop(self):
        gate = TextStream()
        c = TextInput()
        for step in (event(10, 0, "start"), event(10, 5, "final", "línea")):
            ticket = c.submit(*gate.offer(step))
        self.assertTrue(c.current(ticket.seq))
        c.submit(*gate.offer(event(10, 4, "cancel")))
        self.assertFalse(c.current(ticket.seq))
        self.assertIsNone(gate.offer(event(10, 6, "final", "tardío")))
        self.assertIsNone(gate.offer(event(10, 0, "start")))
        self.assertIsNone(gate.offer(event(10, 7, "cancel")))

    def test_no_ack(self):
        for bad in (
            {"kind": "commit", "text": "x"},
            event(1, 1, "final", "x"),
            event(1, 1, "start"),
            event(True, 0, "start"),
            event(2, 0, "start", ""),
            event(1, 9, "partial", "x" * 2049),
            event(1, 4, "final", " "),
            event(1, 2, "final", "\ud800"),
        ):
            dst = io.StringIO()
            with self.assertRaises(ValueError):
                write(records([bad]), dst)
            self.assertEqual(
                [json.loads(x)["kind"] for x in dst.getvalue().splitlines()], ["stop"]
            )

    def test_malformed(self):
        for line in [
            '{"event":"stop","event":"stop"}\n',
            '{"event":"stop"}',
            "[" * 20000 + "\n",
        ]:
            dst = io.StringIO()
            with self.assertRaises(ValueError):
                write(io.StringIO(line), dst)
            self.assertEqual('{"kind":"stop"}\n', dst.getvalue())

    def test_no_partial_final(self):
        self.assertEqual(
            reply([event(3, 0, "start"), event(3, 1, "partial", "no enviar")]),
            [("draft", ""), ("draft", "no enviar"), ("stop", "")],
        )
        self.assertEqual(
            reply([{"event": "stop"}, event(3, 0, "start")]), [("stop", "")]
        )
