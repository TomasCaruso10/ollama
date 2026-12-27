"""Local diagnostic receipts. No microphone, network, provider secrets or GUI."""

import hashlib
import json
import os
import queue
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path.home() / ".local/state/terra-observer"
SESSION = re.compile(r"\d{8}-\d{6}-\d{6}-[0-9a-f]{12}")
LIMIT = 64 * 1024**2


def sessions(root=ROOT):
    if not root.exists():
        return []
    if (
        root.is_symlink()
        or root.stat().st_uid != os.getuid()
        or root.stat().st_mode & 0o077
    ):
        raise PermissionError("private directory required")
    return sorted(
        (
            p
            for p in root.iterdir()
            if SESSION.fullmatch(p.name)
            and not p.is_symlink()
            and p.is_dir()
            and (p / "events.jsonl").is_file()
        ),
        reverse=True,
    )


def prune(root):
    for i, folder in enumerate(sessions(root)):
        if i < 9 and time.time() - folder.stat().st_mtime < 7 * 86400:
            continue
        for p in folder.iterdir():
            if (
                (p.name == "events.jsonl" or re.fullmatch("[0-9a-f]{64}.jpg", p.name))
                and not p.is_symlink()
                and p.is_file()
            ):
                p.unlink()
        if not any(folder.iterdir()):
            folder.rmdir()


def noop(*args, **kwargs):
    pass


class Recorder:
    """Single writer per GTK application, bounded queue; never delay revocation."""

    def __init__(self, root=ROOT, limit=LIMIT):
        self.limit = limit
        self.failed = threading.Event()
        self.done = threading.Event()
        self.pending = queue.Queue(128)
        self.start = time.monotonic()
        self.folder = root / (
            datetime.now().strftime("%Y%m%d-%H%M%S-%f-") + uuid.uuid4().hex[:12]
        )
        self.thread = threading.Thread(target=self.write, daemon=True)
        self.thread.start()

    def __call__(self, event, ticket=0, *, jpeg=None, **fields):
        if self.failed.is_set() or self.done.is_set():
            return
        row = dict(
            event=event,
            id=ticket,
            at=datetime.now().astimezone().isoformat(timespec="milliseconds"),
            ms=round((time.monotonic() - self.start) * 1000),
            **fields,
        )
        try:
            self.pending.put_nowait((row, jpeg))
        except queue.Full:
            self.failed.set()

    def close(self):
        self.done.set()
        self.thread.join(2)

    def write(self):
        try:
            root = self.folder.parent
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            prune(root)
            self.folder.mkdir(mode=0o700)
            fd = os.open(
                self.folder / "events.jsonl",
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600,
            )
            used = 0
            with os.fdopen(fd, "wb", buffering=0) as log:
                while not self.done.is_set() or not self.pending.empty():
                    try:
                        row, jpeg = self.pending.get(timeout=0.05)
                    except queue.Empty:
                        continue
                    path = None
                    if jpeg is not None:
                        row["image"] = hashlib.sha256(jpeg).hexdigest()
                        path = self.folder / (row["image"] + ".jpg")
                        if path.exists():
                            path = None
                    line = (json.dumps(row, ensure_ascii=True) + "\n").encode()
                    used += len(line) + (len(jpeg) if path else 0)
                    if used > self.limit:
                        log.write(b'{"event":"limit","id":0}\n')
                        self.failed.set()
                        return
                    if path:
                        with os.fdopen(
                            os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                            "wb",
                        ) as img:
                            img.write(jpeg)
                    if log.write(line) != len(line):
                        raise OSError("short write")
        except (OSError, TypeError, ValueError):
            self.failed.set()


def rows(folder):
    with (folder / "events.jsonl").open("rb") as f:
        for line in f:
            if line.endswith(b"\n"):
                yield json.loads(line)


def picture(folder, digest):
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("invalid image name")
    data = (folder / (digest + ".jpg")).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("image mismatch")
    return data


def receipt(msg):
    steps = msg.get("steps") or [{}]
    last = steps[-1]
    result = {
        k: last[k]
        for k in ("tokens", "eval_count", "elapsed_us", "remote", "finish")
        if k in last
    }
    if last.get("tokens") and last.get("eval_count") is not None:
        result["nominal_usd"] = (last["tokens"] + 5 * last["eval_count"]) / 1_000_000
    return result


class ObservedPort:
    """Mirror successful portal calls, including releases and partial gestures."""

    def __init__(self, port):
        self.port = port
        self.size, self.node, self.stop = port.size, port.node, port.stop
        self.events = []

    def notify(self, kind, sig, *args):
        self.port.notify(kind, sig, *args)
        self.events.append(
            [kind, *(args[1:] if kind == "PointerMotionAbsolute" else args)]
        )
