"""Two observed views per goal, same visual recall but distinct split policy.

No desktop, action bridge, pass/fail keys, hardcoded query text or reference
answer. Only the two recorded JPEGs and the public request may enter this
experiment. The second turn is conditioned on the model's own answer, not
the answer originally associated with this transition. No physical inputs.
"""

import hashlib
import json
import random
import socket
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_costs import measured
from desktop_wire import FrameCodec, Wire

MODES = ("journal2-minimal", "journal2-anchor-minimal")
PHASES = (("P", 0), ("P", 1), ("Q", 1), ("Q", 0))
NAMES = ("parcel", "rows", "sign", "ticket", "total")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(data):
    return sha(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def cases(base):
    root = Path(base)
    records = []
    for suffix in ("B", "E"):
        for name in NAMES:
            page = root / ("xmasField" + suffix) / name
            _ = verify(page)
            rows = [
                json.loads(line)
                for line in (page / "events.jsonl").read_text().splitlines()
            ]
            applied = [p["id"] for _, k, p in rows if k == "execute"][:2]
            lookup = {p["id"]: p for _, k, p in rows if k == "result"}
            prompts = {p["id"]: p for _, k, p in rows if k == "ask"}
            ensure(len(applied) == 2, "not enough recorded actions")
            p, q = [prompts[i] for i in applied]
            ensure(
                p["goal"] == q["goal"]
                and p["size"] == q["size"] == [800, 600]
                and not p["past"]
                and not p.get("partial"),
                "unexpected inputs",
            )
            views = [lookup[i]["sha"] for i in applied]
            ensure(
                views[0] != views[1]
                and all(sha((page / (v + ".jpg")).read_bytes()) == v for v in views),
                "non-discriminating pair",
            )
            records.append(
                {
                    "where": page.relative_to(root).as_posix(),
                    "goal": p["goal"],
                    "views": views,
                }
            )
    return records


def order(phase):
    ensure(phase in ("P", "Q"), "phase")
    rows = list(range(10))
    random.Random(351977).shuffle(rows)
    return rows if phase == "P" else list(reversed(rows))


def request(idx, goal, earlier):
    # Deliberately offer the literal first completion as public memory.
    # That is a protocol experiment, not a report that a tool was used.
    return {
        "idx": idx,
        "id": idx,
        "seq": 1,
        "goal": goal,
        "size": [800, 600],
        "past": [earlier] if earlier is not None else [],
        "partial": [],
        "receipt": idx - 1 if earlier is not None else 0,
    }


def terminal(answer, j, src, tokens, boundary):
    ensure(
        answer["id"] == answer["idx"] == j
        and answer["sha"] == src
        and answer.get("route") == "next",
        "wrong frame",
    )
    steps = answer["steps"]
    ensure(
        steps and all(c["step"] == i and c["ticket"] == j for i, c in enumerate(steps)),
        "partial delivery",
    )
    end = steps[-1]
    ensure(
        steps[0].get("memory") == ([[j - 1, j - 1]] if tokens else []), "missing recall"
    )
    expected = [tokens, 0] if boundary and tokens else None
    ensure(end.get("history_ends") == expected, "unexpected cut")
    summary = measured(answer)
    ensure(
        summary and (summary["reason"] != "stop" or isinstance(answer["text"], str)),
        "invalid closure",
    )
    return {**summary, "id": j, "view": src, "cuts": expected, "reply": answer["text"]}


def trial(wire, base, records, phase, mode, out):
    events = wire.events()

    def get(event):
        data = next(events)
        ensure(data["event"] == event, "expected " + event)
        return data

    engine = get("ready")
    ensure(
        engine
        == {
            "mode": mode,
            "backend": "Inkling",
            "binary": "realtime22",
            "event": "ready",
        },
        "other engine",
    )
    j = 0
    for n in order(phase):
        wire.send("reset")
        ensure(get("reset_ack")["cleared"] == [j, j], "stale turn")
        row = records[n]
        turns = []
        codec = FrameCodec()
        for view in row["views"]:
            if turns and turns[0]["reason"] != "stop":
                break
            j += 1
            data = (base / row["where"] / (view + ".jpg")).read_bytes()
            ensure(sha(data) == view, "jpeg changed")
            wire.send("frame", idx=j, sha=view, **codec.pack(data))
            ack = get("seen")
            ensure(ack["idx"] == j and ack["sha"] == view, "unobserved")
            sent = request(j, row["goal"], turns[0]["reply"] if turns else None)
            wire.send("ask", **sent)
            answer = next(events)
            while answer["event"] in ("first", "progress"):
                ensure(answer["id"] == j, "interleaved")
                answer = next(events)
            ensure(answer["event"] == "result", "no answer")
            turn = terminal(
                answer, j, view, turns[0]["tokens"] if turns else None, mode == MODES[1]
            )
            turns.append({**turn, "prompt": fingerprint(sent)})
        wire.send("drain")
        receipt = get("drained")["engine"]
        ensure(
            receipt["acks"] == len(turns)
            and receipt["jpeg"] == len(turns)
            and not receipt["during"],
            "receipt",
        )
        print(
            json.dumps(
                {
                    "hash": fingerprint(records),
                    "binary": "realtime22",
                    "mode": mode,
                    "phase": phase,
                    "case": n,
                    "turns": turns,
                },
                ensure_ascii=False,
            ),
            file=out,
            flush=True,
        )
    wire.send("end")
    get("bye")


def run(path, host, peer, phase, mode, seal):
    ensure(mode in MODES and phase in ("P", "Q"), "configuration")
    root = Path(path)
    batch = cases(root.parent)
    ensure(fingerprint(batch) == seal, "data changed")
    root.mkdir(mode=0o700)
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        conn, address = s.accept()
        with conn, (root / "reuse.jsonl").open("x") as output:
            ensure(address[0] == peer, "wrong peer")
            trial(Wire(conn), root.parent, batch, phase, mode, output)
    (root / "finished.sha256").write_text(sha((root / "reuse.jsonl").read_bytes()))


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(fingerprint(cases(sys.argv[2])))
    elif sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit("freeze BASE | run PATH HOST PEER P|Q MODE HASH")
