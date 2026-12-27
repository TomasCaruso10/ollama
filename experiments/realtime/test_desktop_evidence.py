import base64
import hashlib
import random
import unittest

from desktop_evidence import compact, highlights


class TestExact(unittest.TestCase):
    def test_replay_bookmark_only_from_a_recorded_event(self):
        events = [[2.4, "ask", {}], [3.1, "result", {}], [11.2, "result", {}]]
        entry = {"chapter": "Pruebas", "cue": ["result", 2, "Segunda vuelta"]}
        self.assertEqual(highlights(entry, events)["cue"], [11.2, "Segunda vuelta"])
        with self.assertRaises(ValueError):
            highlights(entry, events[:2])
        with self.assertRaises(ValueError):
            highlights({**entry, "cue": ["ask", 0, "a"]}, events)
        self.assertEqual(highlights({}, events), {})

    def test_all_parts_and_distances(self):
        rnd = random.Random(29106)
        first = rnd.randbytes(301)
        pool = {}
        for pixels in (
            first,
            first[:240] + b"A",
            first,
            first[21:],
            first + b"b",
            first[:250] + b"X" + first[250:],
            *(rnd.randbytes(200) for _ in range(9)),
            first[2:],
        ):
            pool[hashlib.sha256(pixels).hexdigest()] = base64.b64encode(pixels).decode()
        packed = compact(pool)
        self.assertTrue(any(isinstance(v, list) for v in packed.values()))
        known = {}
        for k, data in packed.items():
            if isinstance(data, list):
                p, a, b, middle = data
                old = known[p]
                actual = old[:a] + base64.b64decode(middle) + old[len(old) - b :]
            else:
                actual = base64.b64decode(data)
            known[k] = actual
            self.assertEqual(hashlib.sha256(actual).hexdigest(), k)

    def test_not_from_pool(self):
        with self.assertRaises(ValueError):
            compact({"unknown": "QUJD"})
