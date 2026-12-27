"""Blind, non-actuating MLX session protocol tests on recorded screen pixels.

The client only sends a goal once. Subsequent revise commands contain IDs,
not the prompt, semantic content, cached logits or token IDs. A result
committed before a requested revision counts as a race, not a cancellation.
"""

import base64
import hashlib
import json
import random
import statistics
import sys
import time

from bench import OUT, ask, power, server
from continuation import BOUNDARIES
from desktop_node import question
from desktop_refresh import PROBE
from desktop_session import VisualSession
from desktop_stream import read_steps
from direct import request, runnerport

clock = time.monotonic


def design(pairs):
    rows = [
        (n, seq, mode)
        for n, (first, second) in enumerate(pairs)
        for seq, mode in [
            ([first, second], "once"),
            ([first, second, first], "twice"),
        ]
    ]
    random.Random(43046).shuffle(rows)
    return rows


def run_one(link, data, rank, trial, *, native_query=None):
    job, seq, mode = trial
    limit = 30
    if native_query is not None:
        if native_query.get("kind") != "inkling2" or len(seq) > 3:
            raise ValueError("unsupported native turn")
        query = native_query
        limit = 40
    else:
        query = request([""], question(dict(PROBE, size=data["size"])))
        del query["Options"]
        query.update(stream_steps=30, stop=[*BOUNDARIES, "\n"])
    initial = ticket = rank * 4 + 1
    start = clock()
    trace = []
    part = 0
    states = {initial: []}
    receipt = {}
    expected = {}
    closed = set()
    accepted = set()
    ended = {}
    shifts = []
    race = False

    def send_view(key, idx):
        nonlocal part
        raw = data["views"][key]
        if hashlib.sha256(base64.b64decode(raw, validate=True)).hexdigest() != key:
            raise ValueError("bad camera hash")
        message = {"sha256": key}
        if not part or seq[part - 1] != key:
            message["jpeg"] = raw
        expected[idx] = key
        link.send("observe", frame=idx, payload=message)

    send_view(seq[0], ticket)
    link.send("next", frame=ticket, id=ticket, payload=query)
    while True:
        row = link.receive()
        now = clock() - start
        ev = row["event"]
        idx = row.get("id")
        f = row["frame"]
        if f not in expected or (ev != "observed" and idx != f):
            raise ValueError("wrong reference")
        body = row.get("body", {})
        trace.append(
            [now, ev, f, body.get("step"), body.get("agreed"), body.get("provisional")]
        )
        if ev == "observed":
            if f in receipt or row["sha256"] != expected[f]:
                raise ValueError("invalid frame receipt")
            receipt[f] = row["sha256"]
        elif ev == "accepted":
            if (
                f in accepted
                or f not in receipt
                or (f > initial and f - 1 not in closed)
            ):
                raise ValueError("broken replacement fence")
            accepted.add(f)
        elif ev == "discard":
            if f not in accepted or f in closed or f >= ticket:
                raise ValueError("spurious discard")
            closed.add(f)
        elif ev == "conflict":
            if f != ticket or not race or f - 1 not in ended:
                raise ValueError("unexpected revision conflict")
            break
        elif ev in ("step", "result"):
            if (
                f not in accepted
                or f in closed
                or bool(body["finish"]) != (ev == "result")
            ):
                raise ValueError("unbound result")
            state = states[f]
            if body.get("step") != len(state) or len(state) >= limit:
                raise ValueError("bad step")
            state.append(body)
            if ev == "result":
                ended[f] = read_steps(
                    (json.dumps(x) for x in state),
                    lambda: True,
                    lambda r: None,
                    limit,
                    True,
                )
                closed.add(f)
                if f == ticket:
                    break
                race = True
            elif (
                f == ticket
                and part + 1 < len(seq)
                and len(state) == (3 if not part and native_query is None else 1)
            ):
                part += 1
                ticket += 1
                shifts.append(clock() - start)
                states[ticket] = []
                send_view(seq[part], ticket)
                link.send("revise", parent=ticket - 1, id=ticket, frame=ticket)
        else:
            raise ValueError("unexpected session response " + ev)
    if receipt != expected or closed != accepted or len(ended) != 1:
        raise ValueError("incorrect transaction count")
    result = next(iter(ended.values()))
    if native_query is not None:
        terminal = states[next(iter(ended))][-1]
        for key in (
            "changes",
            "tokens",
            "prefill_us",
            "cached",
            "eval_count",
            "eval_us",
            "finish",
        ):
            if key in terminal:
                result[key] = terminal[key]
    return {
        "job": job,
        "mode": mode,
        "views": seq,
        "receipt": receipt,
        "initial": initial,
        "trace": trace,
        "shifts": shifts,
        "closed": sorted(closed),
        "race": race,
        "total": now,
        "final": next(iter(ended)),
        **result,
    }


def run(tag, binary, batch):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as out,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(runnerport(tag))
        try:
            for i, trial in enumerate(design(data["pairs"])):
                print(json.dumps(run_one(link, data, i, trial)), file=out, flush=True)
        finally:
            link.close()
    print(tag, i + 1)


def validate(r, rank, trial):
    job, seq, mode = trial
    first = rank * 4 + 1
    if (r["job"], r["views"], r["mode"]) != (job, seq, mode) or r["initial"] != first:
        raise ValueError("wrong trial")
    count = len(r["shifts"]) + 1
    if count > len(seq) or r["receipt"] != {
        str(first + j): seq[j] for j in range(count)
    }:
        raise ValueError("missing camera confirmation")
    prev = 0
    expected = set()
    accepted = {}
    done = set()
    commits = []
    rejects = []
    tested = agreed = 0
    final = None
    for t, op, k, step, same, provisional in r["trace"]:
        if t < prev or k < first or k >= first + count:
            raise ValueError("incorrect timing or ticket")
        prev = t
        if op == "observed" and k not in expected:
            expected.add(k)
        elif (
            op == "accepted"
            and k not in accepted
            and k in expected
            and (k == first or k - 1 in done)
        ):
            accepted[k] = 0
        elif op == "conflict" and r["race"] and k - 1 in commits and k not in accepted:
            rejects.append(k)
        elif k in accepted and k not in done:
            if op == "discard" and k + 1 in expected:
                done.add(k)
            elif op in ("step", "result") and step == accepted[k]:
                if k > first and step == 0:
                    if not (0 <= same <= provisional <= 16) or provisional < min(
                        16, accepted[k - 1]
                    ):
                        raise ValueError("missing verification")
                    tested += provisional
                    agreed += same
                elif provisional is not None:
                    raise ValueError("unexpected prefix")
                accepted[k] += 1
                if op == "result":
                    done.add(k)
                    commits.append(k)
                    final = t
            else:
                raise ValueError("step order")
        else:
            raise ValueError("stale or malformed response")
    if (
        done != set(accepted)
        or r["closed"] != sorted(done)
        or commits != [r["final"]]
        or bool(rejects) != r["race"]
        or len(expected) != count
        or final != r["total"]
        and not rejects
    ):
        raise ValueError("broken commit boundary")
    return {
        "updated": not rejects
        and count == len(seq)
        and r["final"] == first + len(seq) - 1,
        "tested": tested,
        "agreed": agreed,
        "discarded": len(done) - 1,
        "tail": final - r["shifts"][-1] if r["shifts"] and not rejects else None,
    }


def audit(tag, batch):
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    labels = json.loads((OUT / "xmas" / batch / "labels.json").read_text())
    logs = [json.loads(l) for l in (OUT / (tag + ".jsonl")).read_text().splitlines()]
    for i, (r, trial) in enumerate(zip(logs, design(data["pairs"]), strict=True)):
        r.update(validate(r, i, trial))
        r["changed"] = r["views"][0] != r["views"][1]
        r["correct"] = (
            r["updated"]
            and r["reason"] == "stop"
            and r["text"] == labels[r["views"][-1]]
        )
    for mode in ("once", "twice"):
        for changed in (False, True):
            group = [r for r in logs if r["changed"] == changed and r["mode"] == mode]
            tail = [r["tail"] for r in group if r["tail"] is not None]
            print(
                mode,
                "changed",
                changed,
                "runs",
                len(group),
                {
                    k: sum(r[k] for r in group)
                    for k in (
                        "updated",
                        "correct",
                        "race",
                        "tested",
                        "agreed",
                        "discarded",
                    )
                },
                "tail p50 ms",
                round(statistics.median(tail) * 1000, 1) if tail else None,
            )


if __name__ == "__main__":
    {"run": run, "audit": audit}[sys.argv[1]](*sys.argv[2:])
