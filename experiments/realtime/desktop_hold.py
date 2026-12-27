"""No-actuator stage/commit benchmark. Labels and grading stay on Linux.

Repeated 10 Hz observations are real editor JPEGs recorded earlier. The
delay is an experimental variable, not time saved in the model. Report
both the time since the last draft and the time since the commit.
"""

import base64
import hashlib
import http.client
import json
import queue
import random
import statistics
import sys
import threading
import time

from bench import OUT, ask, power, server
from continuation import BOUNDARIES
from desktop_node import question
from desktop_reactive import turn_payload
from desktop_refresh import PROBE
from desktop_session import VisualSession
from desktop_stream import read_steps
from direct import request, runnerport

now = time.monotonic
MODES = ("direct", "match", "edited", "revert", "ready", "late_edit")


def design(data, limit=12):
    pairs = {a: b for a, b in data["pairs"] if a != b}
    cases = [(mode, a, b) for a, b in list(pairs.items())[:limit] for mode in MODES]
    random.Random(188341).shuffle(cases)
    return cases


def prompt(data, effort, revised=False):
    q = dict(PROBE, size=data["size"])
    if revised:
        q["goal"] += "s"
    if effort:
        return turn_payload(q, effort)
    p = request([""], question(q))
    del p["Options"]
    return dict(p, stream_steps=30, stop=[*BOUNDARIES, "\n"])


def trial(link, inbox, rank, data, effort, case):
    mode, a, b = case
    ticket = rank * 2 + 1
    payload = prompt(data, effort)
    staged = prompt(data, effort, mode in ("edited", "late_edit"))
    t0 = now()
    accepted = discarded = committed = target = sent = 0
    submit = None
    was_ready = False
    trace, frames, parts = [], {}, []
    last = key = 0
    seen = []
    next_frame = t0
    retry = mode in ("edited", "revert", "late_edit")
    start = rank * 1024
    while now() - t0 < 60:
        if now() >= next_frame:
            t = now() - t0
            next_frame = max(next_frame + 0.1, now() + 0.04)
            sent += 1
            key = start + sent
            sha = b if mode == "revert" and sent == 8 else a
            view = {"sha256": sha}
            if last != sha:
                view["jpeg"] = data["views"][sha]
            link.send("observe", frame=key, payload=view)
            last = frames[key] = sha
            if sent == 1 and mode != "direct":
                link.send("stage", frame=key, id=ticket, payload=staged)
            if submit is None and (
                sent == 15
                and mode not in ("ready", "late_edit")
                or was_ready
                and mode in ("ready", "late_edit")
            ):
                submit = now() - t0
                op = "next" if mode == "direct" else "commit"
                link.send(op, frame=key, id=ticket, payload=payload)
                trace.append([submit, op, ticket, key])
                target = key
        try:
            at, p = inbox.get(timeout=max(0, next_frame - now()))
        except queue.Empty:
            continue
        if isinstance(p, BaseException):
            raise p
        t = at - t0
        ev = p["event"]
        frame = p["frame"]
        idx = p.get("id")
        if ev == "observed":
            if frame != start + len(seen) + 1 or frames[frame] != p["sha256"]:
                raise ValueError("wrong echo")
            seen.append(p["sha256"])
            continue
        trace.append([t, ev, idx, frame])
        if idx not in (ticket, ticket + 1) or frame not in frames:
            raise ValueError("unexpected transaction")
        if ev not in ("step", "result") and "body" in p:
            raise ValueError("payload leaked")
        if ev == "accepted":
            accepted += 1
        elif ev == "staged":
            was_ready = True
        elif ev == "working":
            pass
        elif ev == "discard":
            discarded += 1
        elif ev == "committed":
            if (
                submit is None
                or p["sha256"] != a
                or frame != target
                or retry
                or mode == "direct"
            ):
                raise ValueError("not the same candidate")
            committed += 1
        elif ev == "conflict":
            if not retry or discarded != 1 or p["status"] != 409:
                raise ValueError("bad refusal")
            link.send("next", frame=key, id=ticket + 1, payload=payload)
            trace.append([now() - t0, "next", ticket + 1, key])
        elif ev in ("step", "result"):
            if (
                submit is None
                or t < submit
                or idx != ticket + int(retry)
                or accepted != 1 + int(retry)
                or not (mode == "direct" or retry or committed)
            ):
                raise ValueError("uncommitted output")
            parts.append(p["body"])
            if ev == "result":
                result = read_steps(
                    (json.dumps(row) for row in parts),
                    lambda: True,
                    lambda r: None,
                    40,
                    True,
                )
                while len(seen) < sent:
                    _, event = inbox.get(timeout=5)
                    echo = event["frame"]
                    if (
                        event["event"] != "observed"
                        or echo != start + len(seen) + 1
                        or frames[echo] != event["sha256"]
                    ):
                        raise ValueError("incomplete drain")
                    seen.append(event["sha256"])
                return dict(
                    mode=mode,
                    trial=rank,
                    first=a,
                    other=b,
                    frames=seen,
                    submit=submit,
                    total=t,
                    trace=trace,
                    token_steps=len(parts),
                    **result,
                )
        else:
            raise RuntimeError("runner: " + ev)
    raise TimeoutError(mode)


def run(tag, binary, batch, effort="direct", count="12"):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    if effort == "direct":
        effort = None
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    for sha, raw in data["views"].items():
        if hashlib.sha256(base64.b64decode(raw, validate=True)).hexdigest() != sha:
            raise ValueError("wrong image")
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as out,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(
            runnerport(tag), endpoint="converse" if effort else "session"
        )
        inbox = queue.Queue(256)

        def pump():
            try:
                while True:
                    event = link.receive()
                    inbox.put((now(), event), timeout=3)
                    if event["event"] == "bye":
                        break
            except (
                OSError,
                EOFError,
                ValueError,
                RuntimeError,
                http.client.HTTPException,
                queue.Full,
            ) as exc:
                inbox.put((now(), exc), timeout=3)

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        try:
            for i, case in enumerate(design(data, int(count))):
                row = trial(link, inbox, i, data, effort, case)
                print(json.dumps(row), file=out, flush=True)
            link.send("end")
            link.conn.send(b"0\r\n\r\n")
            if inbox.get(timeout=8)[1] != {"event": "bye"}:
                raise ValueError("bad close")
        finally:
            link.close(abort=True)
            thread.join(5)


def validate(row, rank, case):
    mode, a, b = case
    if (row["trial"], row["mode"], row["first"], row["other"]) != (rank, mode, a, b):
        raise ValueError("order")
    frames = row["frames"]
    if not frames or frames != [
        b if mode == "revert" and i == 7 else a for i in range(len(frames))
    ]:
        raise ValueError("camera")
    times = [r[0] for r in row["trace"]]
    if any(not 0 <= t <= row["total"] for t in times):
        raise ValueError("timelines")
    operations = [ev for t, ev, k, f in row["trace"]]
    retry = mode in ("edited", "revert", "late_edit")
    out = rank * 2 + 1 + int(retry)
    if (
        operations.count("accepted") != 1 + int(retry)
        or operations.count("next") != int(retry or mode == "direct")
        or operations.count("result") != 1
    ):
        raise ValueError("admission")
    if (
        operations.count("conflict") != int(retry)
        or operations.count("discard") != int(retry)
        or operations.count("committed") != int(mode in ("ready", "match"))
    ):
        raise ValueError("commit")
    acknowledged = mode == "direct"
    request = None
    for t, ev, k, f in row["trace"]:
        if not rank * 1024 < f <= rank * 1024 + len(frames):
            raise ValueError("event outside camera window")
        if ev == "next":
            request = f
        if ev == "commit":
            if t != row["submit"] or f <= rank * 1024 + 1:
                raise ValueError("missing fresh view")
            request = rank * 1024 + 1
        if ev == "committed" and (t < row["submit"] or k != out):
            raise ValueError("false commit receipt")
        if ev == "committed" or (ev == "accepted" and retry and k == out):
            acknowledged = True
        if ev in ("result", "step") and (
            not acknowledged or k != out or t < row["submit"] or f != request
        ):
            raise ValueError("leak before release")
    if mode in ("ready", "late_edit") and operations.index("staged") > operations.index(
        "commit"
    ):
        raise ValueError("early")
    if (
        operations[-1] != "result"
        or operations.count("step") + 1 != row["token_steps"]
        or row["total"] != times[-1]
    ):
        raise ValueError("truncated")
    return row["total"] - row["submit"]


def score(tag, batch, count="12"):
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    labels = json.loads((OUT / "xmas" / batch / "labels.json").read_text())
    logs = [json.loads(r) for r in (OUT / (tag + ".jsonl")).read_text().splitlines()]
    for i, (r, c) in enumerate(zip(logs, design(data, int(count)), strict=True)):
        r["tail"] = validate(r, i, c)
        r["ok"] = r["reason"] == "stop" and r["text"] == labels[r["first"]]
    for mode in MODES:
        g = [r for r in logs if r["mode"] == mode]
        print(
            mode,
            len(g),
            "correct",
            sum(r["ok"] for r in g),
            "total,tail (ms)",
            [
                round(statistics.median(r[k] for r in g) * 1000, 2)
                for k in ("total", "tail")
            ],
        )
    print("camera", sum(len(r["frames"]) for r in logs))


if __name__ == "__main__":
    {"run": run, "score": score}[sys.argv[1]](*sys.argv[2:])
