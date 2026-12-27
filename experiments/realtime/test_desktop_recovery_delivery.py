import io
import unittest
import zipfile
from pathlib import Path

from desktop_recovery_compare import review_seconds, summarize
from desktop_recovery_delivery import INDEX, MARKS, inspect, labels
from desktop_recovery_essential import SMALL, TITLE, index
from desktop_showcase import SUMS, zipped


class RecoveryArchive(unittest.TestCase):
    def test_members_and_navigation(self):
        items = {
            INDEX: f'<a href="demo.html">Open</a><a href="{SUMS}">SHA</a>'.encode(),
            "demo.html": b"demo",
        }
        data = zipped(items)
        inspect(data, items)
        with self.assertRaises(ValueError):
            inspect(data, items | {"demo.html": b"Demo"})
        for replacement in (b"", b"../demo.html", b"https://example.invalid"):
            broken = items | {INDEX: items[INDEX].replace(b"demo.html", replacement)}
            with self.assertRaises(ValueError):
                inspect(zipped(broken), broken)
        buf = io.BytesIO(data)
        with zipfile.ZipFile(buf, "a") as z:
            z.writestr("extra.txt", "extra")
        with self.assertRaises(ValueError):
            inspect(buf.getvalue(), items)

    def test_compact_release_links_every_member_once(self):
        raw = Path(__file__).with_name("desktop_recovery_home.html").read_bytes()
        intro = index(raw)
        self.assertIn(b"EDICI", intro)
        self.assertNotIn(b"SinCortes.webm", intro)
        self.assertIn(b"default-src 'none'", intro)
        subset = {k: k.encode() for k in SMALL}
        subset[TITLE + ".html"] = b"three"
        subset[INDEX] = intro
        inspect(zipped(subset), subset)
        for omitted in (TITLE + ".html", "Jarvis-Cierre.html"):
            missing = {k: v for k, v in subset.items() if k != omitted}
            with self.assertRaises(ValueError):
                inspect(zipped(missing), missing)
        for malformed in (b"", raw.replace(b'href="Jarvis-Cruce.html"', b"")):
            with self.assertRaises(ValueError):
                index(malformed)

    def test_no_missing_or_impossible_summary(self):
        counts = dict.fromkeys(MARKS, 0)
        self.assertEqual(labels(counts, "G")["@PICK@"], "G")
        for bad in (
            counts | {"REF": 10},
            counts | {"MATCH": 10},
            counts | {"CF": 1},
            counts | {"CJ": 1},
            counts | {"FRESH": True},
            counts | {"CAUTIOUS": 11},
            counts | {"X": 2},
            {"REF": 1},
            counts | {"MIX": "—"},
        ):
            with self.assertRaises(ValueError):
                labels(bad, "G")
        with self.assertRaises(ValueError):
            labels(counts, "J")
        self.assertEqual(labels(dict.fromkeys(MARKS, "—"), "—")["@FRESH@"], "—")

    def test_invalid_checksum(self):
        content = {INDEX: f'<a href="{SUMS}">SHA</a>'.encode()}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(INDEX, content[INDEX])
            z.writestr(SUMS, b"no")
        with self.assertRaises(ValueError):
            inspect(buf.getvalue(), content)

    def test_finish_distinct_from_earlier_review(self):
        retry = (0.4, "reconsider", {"review": ["length", 1]})
        verify = (2.1, "reconsider", {"review": ["verify", 2]})
        end = (5.3, "end", {})
        self.assertIsNone(review_seconds([retry, end]))
        self.assertAlmostEqual(review_seconds([retry, verify, end]), 3.2)
        for events in ([verify, verify, end], [verify]):
            with self.assertRaises(ValueError):
                review_seconds(events)

    def test_do_not_count_unreviewed_as_fast_closures(self):
        row = dict.fromkeys(
            (
                "all",
                "calculated",
                "made",
                "saved",
                "clean",
                "protected",
                "calls",
                "decisions",
                "frames",
                "tokens",
                "inputs",
                "length",
            ),
            0,
        )
        row.update(seconds=5, after_first_done_s=None)
        self.assertIsNone(summarize([row])["median_after_first_done_s"])
        result = summarize([row, row | {"after_first_done_s": 4.2, "all": True}])
        self.assertEqual(result["median_after_first_done_s"], 4.2)
        self.assertEqual(
            (result["all"], result["n"], result["first_done_reviews"]), (1, 2, 1)
        )
