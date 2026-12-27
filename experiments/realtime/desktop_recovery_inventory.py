"""Replay the inventory correction with one different final JPEG, never an executor."""

import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint as filehash
from desktop_recovery_portfolio_check import PROFILES, audit, load, seal
from desktop_recovery_readonly import logs
from desktop_recovery_title_check import observation
from desktop_recovery_transfer import READY
from desktop_reuse import fingerprint, sha
from desktop_wire import FrameCodec, Wire

TAG = "revInventory"
SCENE = "revPortfolio5/job09"
ORDERS = ("AB", "BA")
PHASE = ("stop", "length", "stop", "stop")
MEMORY = ((), (), (), (3,), (3, 4))


def plain(q):
    return {k: v for k, v in q.items() if k not in ("id", "idx", "receipt")}


def prepare(base, new=False):
    path = base / SCENE
    profile = load(base / "revPortfolio.lock.json")["winner"]
    ensure(profile == "R" and audit(path.parent)[path.name]["all"], "unverified source")
    asks, replies, submitted = logs(path)
    ensure(list(asks) == list(replies) == list(range(1, 11)), "unexpected turns")
    ensure(submitted == [3, 4, 5, 6, 7, 8, 10], "wrong submitted inputs")
    ensure(
        tuple(replies[i]["reason"] for i in range(1, 5)) == PHASE
        and replies[4]["text"] == replies[7]["text"]
        and replies[4]["text"].startswith("TYPE ")
        and replies[5]["text"] == "KEY CTRL+A"
        and replies[6]["text"] == "KEY DELETE"
        and replies[8]["text"] == "KEY CTRL+S",
        "not the intended correction",
    )
    for n in range(1, 6):
        mem = [[t, asks[t]["idx"]] for t in MEMORY[n - 1]]
        ensure(
            replies[n]["steps"][0]["memory"] == mem
            and asks[n]["receipt"] == (n - 1 if n > 3 else 0)
            and replies[n]["idx"] == asks[n]["idx"],
            "different source history",
        )
    keys = [replies[n]["sha"] for n in (1, 2, 3, 4, 5, 8)]
    for h in keys:
        ensure(filehash(path / (h + ".jpg")) == h, "photo mismatch")
    delta = observation(*(path / (h + ".jpg") for h in keys[-2:]))
    ensure(
        delta["box"] == [64, 64, 208, 80] and delta["pixels"] == 690,
        "unexpected change",
    )
    spec = {
        "orders": list(ORDERS),
        "events": filehash(path / "events.jsonl"),
        "source": SCENE,
        "client": PROFILES[profile][1],
        "code": filehash(Path(__file__)),
        "protocol": filehash(Path(__file__).with_name("INVENTARIO_RECUPERACION.md")),
        "selection": filehash(base / "revPortfolio.lock.json"),
        "views": keys,
        "delta": delta,
        "prompts": [fingerprint(plain(asks[i])) for i in range(1, 6)],
        "prior": [replies[i]["text"] for i in range(1, 5)],
        "goal": asks[1]["goal"],
        "original": replies[5]["text"],
    }
    if new:
        ensure(
            not any((base / (TAG + order)).exists() for order in ORDERS),
            "already started",
        )
    return spec, seal(base / (TAG + ".lock.json"), spec, new)


def packet(spec, n, offset, past):
    """Only replay replies populate targets and input history. No goal parsing."""
    ensure(1 <= n <= 5 and offset in (0, 5) and len(past) == n - 1, "bad replay step")
    ensure(past == spec["prior"][: n - 1], "previous outputs changed")
    q = {
        "seq": 1,
        "goal": spec["goal"],
        "size": [800, 600],
        "focus": "pointer",
        "partial": [],
        "past": past[2:].copy(),
    }
    if past:
        q["targets"] = past[0]
    if n == 3:
        q["review"] = ["length", 1]
    ensure(fingerprint(q) == spec["prompts"][n - 1], "input changed")
    return dict(
        q, id=offset + n, idx=offset + n, receipt=offset + n - 1 if n > 3 else 0
    )


def expected(spec, arm, n):
    ensure(arm in ("A", "B") and 1 <= n <= 5, "bad condition")
    return spec["views"][n - 1 + int(arm == "B" and n == 5)]


def validate(spec, arm, n, offset, past, row):
    q = packet(spec, n, offset, past)
    ensure(
        row["arm"] == arm
        and row["step"] == n
        and row["id"] == q["id"]
        and row["image"] == expected(spec, arm, n)
        and row["packet"] == fingerprint(q)
        and row["prompt"] == fingerprint(plain(q))
        and row["memory"] == [[offset + k, offset + k] for k in MEMORY[n - 1]],
        "wrong picture, memory or instruction",
    )
    text, reason = row["reply"], row["reason"]
    if n <= 4:
        ensure(
            reason == PHASE[n - 1] and text == spec["prior"][n - 1], "unmatched prefix"
        )
    else:
        ensure(
            (reason == "length" and text is None)
            or (reason == "stop" and isinstance(text, str)),
            "bad result",
        )
    return text


def play(root, host, peer, order):
    ensure(order in ORDERS and root.name == TAG + order, "wrong run")
    spec, lock = prepare(root.parent)
    root.mkdir(mode=0o700)
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c, (root / "answers.jsonl").open("x") as out:
            ensure(addr[0] == peer, "wrong peer")
            wire = Wire(c)
            stream = wire.events()

            def take(kind):
                m = next(stream)
                ensure(m["event"] == kind, "expected " + kind)
                return m

            ensure(take("ready") == READY, "wrong runtime")
            for i, arm in enumerate(order):
                offset = i * 5
                wire.send("reset")
                ensure(take("reset_ack")["cleared"] == [offset, offset], "bad reset")
                codec = FrameCodec()
                past = []
                for n in range(1, 6):
                    idx = offset + n
                    h = expected(spec, arm, n)
                    raw = (root.parent / SCENE / (h + ".jpg")).read_bytes()
                    ensure(sha(raw) == h, "JPEG changed")
                    wire.send("frame", idx=idx, sha=h, **codec.pack(raw))
                    ack = take("seen")
                    ensure(ack["idx"] == idx and ack["sha"] == h, "bad image receipt")
                    q = packet(spec, n, offset, past)
                    wire.send("ask", **q)
                    ans = next(stream)
                    while ans["event"] in ("first", "progress"):
                        ensure(ans["id"] == idx, "stale stream")
                        ans = next(stream)
                    ensure(
                        ans["event"] == "result"
                        and ans["id"] == ans["idx"] == idx
                        and ans["sha"] == h
                        and ans["route"] == "next"
                        and ans["steps"]
                        and all(
                            t["ticket"] == idx and t["step"] == j
                            for j, t in enumerate(ans["steps"])
                        ),
                        "bad transaction",
                    )
                    row = {
                        "lock": lock,
                        "arm": arm,
                        "step": n,
                        "id": idx,
                        "image": h,
                        "prompt": fingerprint(plain(q)),
                        "packet": fingerprint(q),
                        "memory": ans["steps"][0].get("memory"),
                        "reply": ans["text"],
                        "reason": ans["reason"],
                    }
                    print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
                    past.append(validate(spec, arm, n, offset, past, row))
                wire.send("drain")
                ack = take("drained")["engine"]
                ensure(ack["acks"] == 5 and not ack["during"], "incomplete stream")
                print(arm, past[-1], flush=True)
            wire.send("end")
            take("bye")
    with (root / "closed").open("x") as f:
        f.write(filehash(root / "answers.jsonl"))


def review(spec, lock, order, rows):
    ensure(order in ORDERS and len(rows) == 10, "incomplete block")
    result = {}
    for i, arm in enumerate(order):
        past = []
        for n in range(1, 6):
            row = rows[i * 5 + n - 1]
            ensure(row["lock"] == lock, "different sources")
            past.append(validate(spec, arm, n, i * 5, past, row))
        result[arm] = past[-1]
    return result


def check(base, order):
    ensure(order in ORDERS, "unexpected order")
    spec, lock = prepare(base)
    name = TAG + order
    root = base / name
    data = (root / "answers.jsonl").read_bytes()
    ensure((root / "closed").read_text() == sha(data), "missing proof")
    marker = {
        "tag": name,
        "source": spec["client"],
        "protocol": lock,
        "binary": READY["binary"],
    }
    ensure(load(root.with_suffix(".client.json")) == marker, "wrong client")
    return review(spec, lock, order, [json.loads(s) for s in data.splitlines()])


if __name__ == "__main__":
    op, folder, *rest = sys.argv[1:]
    b = Path(folder)
    if op == "register":
        print(prepare(b, True)[1])
    elif op == "play":
        play(b, *rest)
    elif op == "check":
        for order in rest or ORDERS:
            print(order, check(b, order))
    else:
        sys.exit("register ROOT | play PATH HOST PEER AB|BA | check ROOT [AB|BA]")
