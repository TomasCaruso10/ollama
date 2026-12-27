"""Read historical frame records; no UI or desktop launcher."""

import base64
import io
import json
import re

from PIL import Image


class Feed:
    def __init__(self, path):
        self.path = path
        self.pos = 0

    def read(self):
        events = self.path / "events.jsonl"
        if not events.exists():
            return
        with events.open("rb") as f:
            f.seek(self.pos)
            for line in f:
                if not line.endswith(b"\n"):
                    break
                self.pos += len(line)
                yield json.loads(line)

    def image(self, sha):
        if not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise ValueError("bad frame id")
        buf = io.BytesIO()
        with Image.open(self.path / (sha + ".jpg")) as raw:
            if raw.size != (800, 600):
                raise ValueError("not the live desktop size")
            raw.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue())
