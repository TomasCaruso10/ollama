"""Isolated observation-window peer. No action parser, targets or desktop."""

import base64
import hashlib
import json
import socket
import sys
from pathlib import Path
from time import monotonic_ns

from desktop_window import Window, verify_window
from desktop_wire import Wire

BASE = {
    "desktop_window.py": "b565b12f6907894532beb360f6a04f973645275a6179af80ab574b2f7bd6d759",
    "desktop_reactive.py": "7b77e08f2f596da109e38456ebd50b99401d0b325fbfaa798162eb3ebc3c75bb",
    "desktop_reflect.py": "6462385de6e73dfeb3cc6f7822b51d37f6eacad63146c5f89db7b34860955713",
    "desktop_contract.py": "ee5c72e858d8b8738c81d97d2e7bef9fec074b2a3e7d45cf3f45349079c8bb4f",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity():
    import desktop_contract
    import desktop_reactive
    import desktop_reflect
    import desktop_window

    paths = [
        Path(m.__file__)
        for m in (desktop_contract, desktop_reactive, desktop_reflect, desktop_window)
    ]
    result = {p.name: sha(p.read_bytes()) for p in paths}
    if result != BASE:
        raise ValueError("different modules")
    return {**result, Path(__file__).name: sha(Path(__file__).read_bytes())}


def query(text):
    if not isinstance(text, str) or not 0 < len(text.encode()) <= 8192:
        raise ValueError("invalid request")
    return {"goal": text, "size": [800, 600], "past": [], "focus": "pointer"}


def observe(backend, message, counter):
    if (
        set(message) != {"event", "index", "text", "images"}
        or message["event"] != "check"
        or message["index"] != counter
    ):
        raise ValueError("foreign query")
    images = message["images"]
    if not isinstance(images, list) or len(images) not in (1, 2):
        raise ValueError("invalid count")
    signatures = [sha(base64.b64decode(v, validate=True)) for v in images]
    rows = []
    start = monotonic_ns()
    reply = backend.run(
        query(message["text"]),
        images[-1],
        lambda: True,
        rows.append,
        prior_views=tuple(images[:-1]),
    )
    elapsed = (monotonic_ns() - start) // 1000
    verify_window(rows, signatures)
    end = rows[-1]
    if reply["reason"] not in ("length", "stop") or end["finish"] not in (
        "length",
        "eos",
    ):
        raise ValueError("incomplete answer")
    if (reply["reason"] == "stop") != (end["finish"] == "eos" and end["eos"]):
        raise ValueError("different terminal")
    return {
        "index": counter,
        "text_sha": sha(message["text"].encode()),
        "window": end["window"],
        "changes": end.get("changes", []),
        "reason": reply["reason"],
        "reply": reply["text"],
        "elapsed_us": elapsed,
    }


def client(host, port, tag):
    from bench import OUT, ask, power, server
    from direct import runnerport

    if "AC Power" not in power() or tag not in {
        "revGlance1",
        "revGlance2",
        "revGlance3",
    }:
        raise RuntimeError("wrong run or no AC")
    checked = identity()
    receipt = Path(__file__).with_name(tag + ".receipt")
    with receipt.open("x") as stream:
        print("start-" + tag, checked[Path(__file__).name], file=stream)
    with server("realtime25", tag, 32 << 20, supervised=True) as api:
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        with socket.create_connection((host, int(port)), timeout=20) as sock:
            backend = Window.connect(runnerport(tag))
            try:
                wire = Wire(sock)
                stream = wire.events()
                wire.send("ready", sources=checked, tag=tag, binary="realtime25")
                for i in range(1, 33):
                    result = observe(backend, next(stream), i)
                    wire.send("result", **result)
                if next(stream) != {"event": "end"} or identity() != checked:
                    raise ValueError("bad end")
                backend.reset_epoch()
                wire.send("bye")
            finally:
                backend.close()
    if identity() != checked:
        raise ValueError("changed source")
    with receipt.open("a") as stream:
        print("closed-" + tag, checked[Path(__file__).name], file=stream)


if __name__ == "__main__":
    client(*sys.argv[1:])
