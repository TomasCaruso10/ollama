import base64
import json
import unittest

from desktop_evidence import compact, src_hash
from desktop_showcase import digest, unpack, verify_page, zipped


def make_page(images):
    keys = list(images)
    events = [[float(i), i + 1, k] for i, k in enumerate(keys)]
    data = {
        "pool": compact(images),
        "cases": [{"frames": events, "fingerprint": digest(b"events"), "dropped": 0}],
    }
    return (
        "<meta content=\"default-src 'none'; script-src 'sha256-"
        + src_hash(b"0")
        + '\'"><script type="application/json" id="records">'
        + json.dumps(data)
        + "</script><script>0</script>"
    ).encode()


class OfflineTest(unittest.TestCase):
    def setUp(self):
        self.files = {
            digest(x): base64.b64encode(x).decode()
            for x in (b"x" * 300, b"x" * 288 + b"aa", b"x" * 288 + b"ab")
        }

    def test_valid(self):
        self.assertEqual(verify_page(make_page(self.files), 1), (1, 3, 3))

    def test_missing_or_invalid(self):
        page = make_page(self.files)
        self.assertRaises(ValueError, verify_page, page, 2)
        self.assertRaises(
            ValueError, verify_page, page.replace(b"<script>0", b"<script>1"), 1
        )
        q = dict(self.files)
        q[next(iter(q))] = base64.b64encode(b"wrong").decode()
        self.assertRaises(ValueError, unpack, q)
        self.assertRaises(
            ValueError, verify_page, page.replace(b'"dropped": 0', b'"dropped": 1'), 1
        )

    def test_unsafe_name(self):
        self.assertRaises(ValueError, zipped, {"../out.md": b"wrong"})
