"""Positive and negative state-transition checks against the experimental runner.

No screen or actuator. All frames come from a held-out laboratory fixture.
Counters reflect logical reachability; they are not a physical memory purge.
"""

import hashlib
import json
import statistics
import sys
import time

from bench import OUT, ask, power, server
from desktop_reactive import turn_payload
from desktop_session import VisualSession
from direct import runnerport


def check(x):
    if not x:
        raise ValueError("epoch protocol mismatch")


def test(link, frames):
    check(link.can_forget)
    current = highest = 0
    previous = None
    stats = []
    cases = []

    def recv(name, ticket=0, index=0):
        r = link.receive()
        check(
            r["event"] == name
            and r.get("id", 0) == ticket
            and r.get("frame", 0) == index
        )
        return r

    def barrier(publication=None):
        start = time.monotonic()
        link.send("forget")
        if publication:
            row = recv("discard", highest, current)
            check("body" not in row)
        event = recv("forgotten", highest, current)
        check("body" not in event)
        stats.append([current, highest, round(1000 * (time.monotonic() - start), 3)])

    def observe(digest):
        nonlocal current, previous
        current += 1
        previous = digest
        params = {"sha256": digest, "jpeg": frames["views"][digest]}
        link.send("observe", frame=current, payload=params)
        check(recv("observed", 0, current)["sha256"] == digest)

    def payload(effort="none", after=0):
        p = turn_payload(
            {"size": [800, 600], "goal": "Indicar WAIT.", "past": []}, effort
        )
        p.update(depth=1, scope="same", after=after, budget=120)
        return p

    def submit(cmd, p):
        nonlocal highest
        highest += 1
        link.send(cmd, id=highest, frame=current, payload=p)
        recv("accepted", highest, current)

    def result():
        for i in range(12):
            row = link.receive()
            check(row["id"] == highest and row["frame"] == current)
            body = row["body"]
            check(body["step"] == i)
            if row["event"] == "result":
                check(body["finish"] == "eos" and body["eos"] and body["memory"] == [])
                return body["message"]
            check(row["event"] == "step" and "message" not in body)
        raise ValueError("missing final")

    barrier()
    for idx, code in enumerate(frames["starts"][:4]):
        observe(code)
        submit("next", payload("low"))
        first = recv("step", highest, current)
        check(first["body"]["step"] == 0 and "message" not in first["body"])
        barrier(True)
        observe(previous)
        stage = payload()
        for field in ("scope", "depth", "after"):
            del stage[field]
        submit("stage", stage)
        while True:
            part = link.receive()
            check(
                part["frame"] == current
                and part["id"] == highest
                and "body" not in part
            )
            if part["event"] == "staged":
                break
            check(part["event"] == "working")
        barrier(True)
        observe(previous)
        link.send("commit", id=highest, frame=current, payload=stage)
        recv("conflict", highest, current)
        submit("next", payload())
        first_reply = result()
        prior = highest
        barrier()
        observe(previous)
        submit("next", payload(after=prior))
        err = recv("error", highest, current)
        check("body" not in err and err["status"] == 409)
        submit("next", payload())
        second_reply = result()
        barrier()
        cases.append(
            {"pair": idx, "same_output": first_reply == second_reply, "source": code}
        )
    return {"attempts": cases, "acks": stats, "high": [current, highest]}


def run(tag, binary, batch):
    check("AC Power" in power())
    raw = (OUT / (batch + ".input.json")).read_bytes()
    data = json.loads(raw)
    with server(binary, tag, 32 << 20) as port:
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(runnerport(tag), endpoint="converse")
        try:
            r = test(link, data)
        except BaseException:
            link.close(abort=True)
            raise
        else:
            link.close()
    r.update(tag=tag, binary=binary, source=hashlib.sha256(raw).hexdigest())
    with (OUT / (tag + ".epoch.json")).open("x") as f:
        json.dump(r, f)
    print(json.dumps(r, separators=(",", ":")))


def audit(r):
    count = len(r["attempts"])
    check(count == 4 and r["high"] == [count * 4, count * 5])
    marks = [(0, 0)] + [
        (a + 4 * i, b + 5 * i)
        for i in range(count)
        for a, b in [(1, 1), (2, 2), (3, 3), (4, 5)]
    ]
    check(marks == [(a, b) for a, b, _ in r["acks"]])
    waits = [r["acks"][j][2] for j in range(1, len(marks), 4)]
    print(
        "acks",
        len(marks),
        "paired same",
        sum(d["same_output"] for d in r["attempts"]),
        "during (ms)",
        statistics.median(waits),
    )


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        audit(json.load(sys.stdin))
