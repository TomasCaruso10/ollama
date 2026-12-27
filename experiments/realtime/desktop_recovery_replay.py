"""Closed replay of the Monte divergence; neither a keyboard nor a live desktop."""

import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_reuse import fingerprint, sha
from desktop_wire import FrameCodec, Wire

SOURCES = ("revTryJ/briefright", "revSlipA/briefright")
MODE = "proof-journal2-anchor-minimal"


def trace(folder):
    verify(folder)
    rows = list(map(json.loads, (folder / "events.jsonl").read_text().splitlines()))
    prompts = {p["id"]: p for _, k, p in rows if k == "ask"}
    accepted = {p["id"] for _, k, p in rows if k == "executed"}
    path = []
    typed = 0
    for _, k, p in rows:
        if k != "result":
            continue
        item = prompts[p["id"]]
        q = {k: v for k, v in item.items() if k not in ("id", "idx", "receipt")}
        ensure(
            p["reason"] == "stop" and p["idx"] == item["idx"] and "parent" not in item,
            "incomplete source",
        )
        path.append((q, p["sha"], p["text"]))
        if typed == 3:
            return path
        if len(path) > 1:
            ensure(p["id"] in accepted, "not delivered")
            typed += int(p["text"].startswith("TYPE "))
    raise ValueError("missing probe")


def pair(base):
    a, b = [trace(base / s) for s in SOURCES]
    ensure(
        a[:-1] == b[:-1] and a[-1][0] == b[-1][0] and a[-1][1] != b[-1][1],
        "not isolated",
    )
    return a, b


def run(folder, host, peer, order, mode):
    root = Path(folder)
    paths = pair(root.parent)
    ensure(order in ("AB", "BA") and mode == MODE, "wrong design")
    root.mkdir(mode=0o700)
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c, (root / "answers.jsonl").open("x") as out:
            ensure(addr[0] == peer, "peer")
            wire = Wire(c)
            stream = wire.events()

            def take(kind):
                v = next(stream)
                ensure(v["event"] == kind, kind)
                return v

            ensure(
                take("ready")
                == {
                    "event": "ready",
                    "backend": "Inkling",
                    "mode": mode,
                    "binary": "realtime25",
                },
                "runner",
            )
            index = 0
            for name in order:
                slot = "AB".index(name)
                wire.send("reset")
                ensure(take("reset_ack")["cleared"] == [index, index], "reset")
                codec = FrameCodec()
                past = []
                receipt = 0
                targets = None
                turns = paths[slot]
                for j, (source, digest, _) in enumerate(turns):
                    index += 1
                    q = {
                        "goal": source["goal"],
                        "past": past.copy(),
                        "size": [800, 600],
                        "seq": 1,
                        "partial": [],
                        "focus": "pointer",
                    }
                    if targets is not None:
                        q["targets"] = targets
                    ensure(q == source, "earlier inference diverged")
                    data = (
                        root.parent / SOURCES[slot] / (digest + ".jpg")
                    ).read_bytes()
                    ensure(sha(data) == digest, "image")
                    wire.send("frame", idx=index, sha=digest, **codec.pack(data))
                    seen = take("seen")
                    ensure(
                        seen["sha"] == digest and seen["idx"] == index, "missing frame"
                    )
                    wire.send("ask", id=index, idx=index, receipt=receipt, **q)
                    r = next(stream)
                    while r["event"] in ("first", "progress"):
                        ensure(r["id"] == index, "other turn")
                        r = next(stream)
                    ensure(
                        r["event"] == "result"
                        and r["id"] == r["idx"] == index
                        and r["sha"] == digest
                        and r["reason"] == "stop"
                        and r["route"] == "next",
                        "reply",
                    )
                    previous = list(range(index - len(past), index))
                    if len(previous) > 2:
                        previous = [previous[0], previous[-1]]
                    memory = r["steps"][0].get("memory")
                    ensure(memory == [[x, x] for x in previous], "memory")
                    row = {
                        "arm": name,
                        "j": j,
                        "view": digest,
                        "q": fingerprint(q),
                        "memory": [index - x for x, _ in memory],
                        "reply": r["text"],
                    }
                    print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
                    if j == 0:
                        targets = r["text"]
                    else:
                        past.append(r["text"])
                        receipt = index
                wire.send("drain")
                ensure(take("drained")["engine"]["acks"] == len(turns), "missing views")
                print(name, len(turns), r["text"], flush=True)
            wire.send("end")
            take("bye")
    (root / "closed").write_text(sha((root / "answers.jsonl").read_bytes()))


def check(folder, order):
    root = Path(folder)
    raw = (root / "answers.jsonl").read_bytes()
    ensure(sha(raw) == (root / "closed").read_text(), "incomplete")
    paths = pair(root.parent)
    rows = list(map(json.loads, raw.splitlines()))
    n = len(paths[0])
    ensure(len(rows) == 2 * n, "wrong count")
    for i, row in enumerate(rows):
        j = i % n
        name = order[i // n]
        q, digest, answer = paths["AB".index(name)][j]
        ensure(
            row["arm"] == name
            and row["j"] == j
            and row["q"] == fingerprint(q)
            and row["view"] == digest,
            "wrong probe",
        )
        ensure(row["reply"] == answer or j == n - 1, "prior divergence")
    ensure(
        rows[: n - 1] == [x | {"arm": order[0]} for x in rows[n : 2 * n - 1]],
        "different receipt",
    )
    ensure(rows[n - 1]["memory"] == rows[-1]["memory"], "context")
    return {r["arm"]: r["reply"] for r in rows[n - 1 :: n]}


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(*sys.argv[2:])
    elif sys.argv[1] == "check":
        print(check(*sys.argv[2:]))
