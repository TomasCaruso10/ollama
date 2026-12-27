"""Replay two pairs of observed failure paths through unmodified lab binaries.

No workspace access by the model, no executor, no accepted-action labels.
The next image is fixed during design, not a result of acting on the reply.
Condition a later request on this replay's preceding public replies only.
"""

import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_costs import measured
from desktop_reuse import fingerprint, request, sha
from desktop_wire import FrameCodec, Wire

MODE = "journal2-anchor-minimal"
SOURCES = (
    ("xmasFieldHold/sign", [20, 21]),
    ("xmasRegress25/sign", [22, 23]),
    ("xmasTranscriptB/live", [2, 3, 4]),
    ("xmasTranscriptE/live", [2, 3, 4]),
)


def validate(spec):
    ensure(len(spec) == 4, "four paths required")
    for left, right, count in ((spec[0], spec[1], 2), (spec[2], spec[3], 3)):
        ensure(left["goal"] == right["goal"] and bool(left["goal"]), "text changed")
        a, b = left["views"], right["views"]
        ensure(
            len(a) == len(b) == count
            and a[1] != b[1]
            and a[:1] + a[2:] == b[:1] + b[2:],
            "not isolated",
        )


def design(base):
    trials = []
    for tag, ids in SOURCES:
        folder = base / tag
        verify(folder)
        raw = (folder / "events.jsonl").read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        asks = {p["id"]: p for _, k, p in rows if k == "ask"}
        views = {p["idx"]: p["sha"] for _, k, p in rows if k == "frame"}
        goals = {asks[j]["goal"] for j in ids}
        ensure(
            len(goals) == 1 and all(asks[j]["size"] == [800, 600] for j in ids),
            "unexpected task",
        )
        trials.append(
            {
                "source": tag,
                "proof": sha(raw),
                "goal": goals.pop(),
                "views": [views[asks[j]["idx"]] for j in ids],
            }
        )
    validate(trials)
    return trials


def play(root, host, peer, binary, order, seal):
    base = root.parent
    trials = design(base)
    ensure(
        fingerprint(trials) == seal
        and binary in ("realtime24", "realtime25")
        and order in ("P", "Q"),
        "config",
    )
    root.mkdir(mode=0o700)
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(100)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c, (root / "answers.jsonl").open("x") as out:
            ensure(addr[0] == peer, "wrong peer")
            wire = Wire(c)
            stream = wire.events()

            def take(event):
                ans = next(stream)
                ensure(ans["event"] == event, event)
                return ans

            ensure(
                take("ready")
                == {
                    "event": "ready",
                    "mode": MODE,
                    "backend": "Inkling",
                    "binary": binary,
                },
                "wrong engine",
            )
            index = 0
            for n in (0, 3, 1, 2) if order == "P" else (2, 1, 3, 0):
                item = trials[n]
                turns = []
                past = []
                codec = FrameCodec()
                wire.send("reset")
                ensure(
                    take("reset_ack")["cleared"] == [index, index],
                    "reset not confirmed",
                )
                for key in item["views"]:
                    index += 1
                    data = (base / item["source"] / (key + ".jpg")).read_bytes()
                    ensure(sha(data) == key, "new image")
                    wire.send("frame", idx=index, sha=key, **codec.pack(data))
                    seen = take("seen")
                    ensure(seen["idx"] == index and seen["sha"] == key, "missed frame")
                    q = request(index, item["goal"], past[-1] if past else None)
                    q["past"] = past.copy()
                    wire.send("ask", **q)
                    ans = next(stream)
                    while ans["event"] in ("first", "progress"):
                        ensure(ans["id"] == index, "unexpected progress")
                        ans = next(stream)
                    ensure(
                        ans["event"] == "result"
                        and ans["id"] == ans["idx"] == index
                        and ans["sha"] == key
                        and ans["route"] == "next",
                        "wrong result",
                    )
                    steps = ans["steps"]
                    ensure(
                        all(
                            x["ticket"] == index and x["step"] == j
                            for j, x in enumerate(steps)
                        ),
                        "bad ticket",
                    )
                    memory = steps[0].get("memory")
                    ensure(
                        memory == [[j, j] for j in range(index - len(turns), index)],
                        "history",
                    )
                    stats = measured(ans)
                    ensure(stats is not None, "counters")
                    turns.append(
                        {
                            "view": key,
                            "reply": ans["text"],
                            "metrics": stats,
                            "history": memory,
                            "prompt": fingerprint(q),
                        }
                    )
                    if stats["reason"] != "stop":
                        break
                    past.append(ans["text"])
                wire.send("drain")
                receipt = take("drained")["engine"]
                ensure(
                    receipt["acks"] == len(turns) and not receipt["during"], "receipt"
                )
                print(
                    json.dumps(
                        {
                            "seal": seal,
                            "binary": binary,
                            "order": order,
                            "case": n,
                            "turns": turns,
                        },
                        ensure_ascii=False,
                    ),
                    file=out,
                    flush=True,
                )
            wire.send("end")
            take("bye")
    (root / "finished.sha256").write_text(sha((root / "answers.jsonl").read_bytes()))


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(fingerprint(design(Path(sys.argv[2]))))
    elif sys.argv[1] == "play":
        play(Path(sys.argv[2]), *sys.argv[3:])
    else:
        sys.exit("freeze ROOT | play PATH HOST PEER BINARY ORDER HASH")
