"""Real MLX transport probe: withdraw latest response in three orderings.

No input injection or desktop is attached. The first model reply is replayed
as confirmed in this protocol test only, never counted as task completion.
"""

import base64
import json
import sys
import time

from bench import OUT, ask, power, server
from desktop_groupmatch import digest, encode, require, validate
from desktop_reactive import Bridge
from desktop_session import VisualSession
from desktop_wire import FrameCodec
from direct import runnerport


class Receiver:
    def __init__(self):
        self.rows = []

    def send(self, event, **data):
        self.rows.append(dict(event=event, **data))


def sample(link, data, mode, index):
    wire = Receiver()
    bridge = Bridge(
        wire,
        link,
        None,
        effort="minimal",
        depth=2,
        anchor=True,
        changes=2,
        grouped=True,
        resume=True,
    )
    codec = FrameCodec()
    keys, goal, size = data["seq"][index]
    first = link.job_cursor + 1
    require(first == link.frame_cursor + 1, "cursor")
    before = link.ack_count
    t0 = time.monotonic()

    def send(key, hist):
        sha = keys[key - first + 1]
        bridge.desktop(
            dict(
                event="frame",
                idx=key,
                sha=sha,
                **codec.pack(base64.b64decode(data["images"][sha])),
            )
        )
        bridge.desktop(
            {
                "event": "ask",
                "id": key,
                "idx": key,
                "seq": 1,
                "goal": goal,
                "past": hist,
                "receipt": first if hist else 0,
                "partial": [],
                "size": size,
            }
        )
        return sha

    def cancel():
        # Duplicates are permitted on the desktop channel only.
        for _ in range(2):
            bridge.desktop({"event": "cancel", "id": first + 1})

    def wait(key, when=None):
        while key in bridge.jobs:
            update = link.receive()
            if when == "crossed" and update["event"] == "result":
                cancel()
            bridge.event(update)
            if when == "active" and update["event"] == "accepted":
                cancel()
        require(
            wire.rows[-1]["event"] == "result" and wire.rows[-1]["id"] == key, "answer"
        )
        return wire.rows[-1]

    hashes = [send(first, [])]
    a = wait(first)
    require(a["reason"] == "stop" and a["steps"][0]["memory"] == [], "missing anchor")
    hist = [a["text"]]
    hashes.append(send(first + 1, hist))
    b = wait(first + 1, mode)
    if mode == "offered":
        require(
            b["reason"] == "stop" and b["steps"][0]["memory"] == [[first, first]],
            "no offer",
        )
        cancel()
    else:
        require(b["reason"] == "cancelled" and b["text"] is None, "withdrew too late")
    hashes.append(send(first + 2, hist))
    c = wait(first + 2)
    require(
        c["reason"] in {"stop", "length"}
        and c["steps"][0]["memory"] == ([[first, first]] if link.can_rewind else []),
        "bad new baseline",
    )
    require((c["reason"] == "stop") == isinstance(c["text"], str), "invented output")
    require(
        link.ack_count == before + 1
        and not link.nacks
        and bridge.received == 3
        and not bridge.jobs
        and not bridge.pending,
        "receipt",
    )
    return {
        "mode": mode,
        "seq": index,
        "first": first,
        "sha": hashes,
        "results": [
            [
                x["reason"],
                x["text"],
                x["steps"][0]["memory"] if x["reason"] != "cancelled" else None,
            ]
            for x in (a, b, c)
        ],
        "acks": link.ack_count - before,
        "tokens": c["steps"][-1]["eval_count"],
        "usable": c["reason"] == "stop",
        "rewind": link.can_rewind,
        "elapsed": time.monotonic() - t0,
    }


def run(tag, binary, batch):
    raw = (OUT / "xmas" / (batch + ".in.json")).read_bytes()
    data = json.loads(raw)
    validate(data)
    path = OUT / "xmas" / (tag + ".late.jsonl")
    require("AC Power" in power(), "AC required")
    with path.open("xb") as out, server(binary, tag, 32 << 20) as api:
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(
            runnerport(tag), endpoint="converse", timeout=100, rewind=True
        )
        try:
            for n, mode in enumerate(
                ("active", "crossed", "offered", "offered", "crossed", "active")
            ):
                require("AC Power" in power(), "AC required")
                link.send("forget")
                require(link.receive()["event"] == "forgotten", "reset")
                row = sample(link, data, mode, n)
                out.write(encode(dict(binary=binary, batch=digest(raw), **row)) + b"\n")
                out.flush()
        except BaseException:
            link.close(abort=True)
            raise
        link.close()
    print(tag, digest(path.read_bytes()))


if __name__ == "__main__":
    run(*sys.argv[1:])
