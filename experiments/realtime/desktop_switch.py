"""Blind, non-actuating refresh test on recorded, isolated desktop frames.

A change is delivered immediately after a chosen token. The conventional
answer, restarting, and carrying prefix IDs are compared offline. No expected
digits, scheduling decisions based on text, or OS calls in the provider.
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
from desktop_feed import Feed
from desktop_node import question
from desktop_refresh import PROBE
from desktop_stream import read_steps
from direct import request, runnerport

METHODS = ("hold", "restart", "carry")
VERIFICATION = ("restart", "verify")
clock = time.monotonic


def experiment(engine, pool, old, new, size, method, after, number):
    if method not in METHODS + VERIFICATION or after < 1:
        raise ValueError("invalid experiment")
    q = dict(PROBE, size=size)
    link = engine.link
    mark = number * 3
    question_text = question(q)

    def observe(frame, key):
        link.observe(frame, key, base64.b64decode(pool[key], validate=True))

    def payload(key, ids):
        req = request([pool[key]], question_text)
        req.pop("Options")
        return dict(req, stream_steps=30, stop=[*BOUNDARIES, "\n"], previous=ids)

    def finish(rows):
        if not rows:
            raise RuntimeError("no final output")
        return read_steps(
            (json.dumps(x) for x in rows), lambda: True, lambda row: None, 30, True
        )

    trigger = None
    expired = False
    ack = link.ack_count
    provisional = []
    switch_step = None

    def notice(row):
        nonlocal trigger, expired, switch_step
        if trigger is not None or row["finish"]:
            return
        provisional.append(row["token"])
        if len(provisional) == after:
            trigger = clock()
            switch_step = link.ticket
            observe(mark + 2, new)
            if old != new and method != "hold":
                expired = True
                link.interrupt()

    observe(mark + 1, old)
    engine.select(mark + 1)
    start = clock()
    rows = link.exchange(payload(old, []), lambda: not expired, notice)
    replaced = None
    carried = []
    if expired:
        if rows:
            raise RuntimeError("revoked output escaped")
        rejected = clock()
        engine.select(mark + 2)
        if method in ("carry", "verify"):
            carried = list(provisional)
        incoming = payload(new, carried)
        if method == "verify":
            incoming["verify_previous"] = True
        rows = link.exchange(incoming, lambda: True)
        replaced = rejected - trigger
    t = clock()
    result = finish(rows)
    report = engine.frame_summary()
    return {
        "old": old,
        "new": new,
        "method": method,
        "after": after,
        "delivered": trigger is not None,
        "trigger_ticket": switch_step,
        "terminal_ticket": link.ticket,
        "frame": link.frame_id,
        "initial_frame": mark + 1,
        "carried": len(carried),
        "agreed": rows[0].get("agreed"),
        "checked": rows[0].get("provisional"),
        "retired": replaced,
        "receipts": report,
        "ack_count": link.ack_count - ack,
        "total": t - start,
        "remaining": None if trigger is None else t - trigger,
        "tokens": len(rows),
        "cached": rows[0]["cached"],
        **result,
    }


def run(tag, binary, batch, after="1", suite="standard"):
    methods = {"standard": METHODS, "verify": VERIFICATION}[suite]
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    pool = data["views"]
    for k, s in pool.items():
        if hashlib.sha256(base64.b64decode(s, validate=True)).hexdigest() != k:
            raise ValueError("image mismatch")
    conditions = list(enumerate(data["pairs"]))
    rng = random.Random(348901)
    rng.shuffle(conditions)
    n = 0
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as dest,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        engine = Feed(runnerport(tag), question)
        try:
            for i, (old, new) in conditions:
                for method in rng.sample(methods, k=len(methods)):
                    row = experiment(
                        engine, pool, old, new, data["size"], method, int(after), n
                    )
                    print(json.dumps(dict(row, job=i)), file=dest, flush=True)
                    n += 1
        finally:
            engine.close()
    print(tag, n, "trials")


def analyze(tag, batch, suite="standard"):
    methods = {"standard": METHODS, "verify": VERIFICATION}[suite]
    labels = json.loads((OUT / "xmas" / batch / "labels.json").read_text())
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    jobs = data["pairs"]
    for sha, jpeg in data["views"].items():
        if hashlib.sha256(base64.b64decode(jpeg, validate=True)).hexdigest() != sha:
            raise ValueError("altered inputs")
    rows = [
        json.loads(line) for line in (OUT / (tag + ".jsonl")).read_text().splitlines()
    ]
    if len(rows) != len(jobs) * len(methods) or {
        (r["job"], r["method"]) for r in rows
    } != {(n, m) for n in range(len(jobs)) for m in methods}:
        raise ValueError("incomplete design")
    prev_ticket = 0
    for n, r in enumerate(rows):
        if [r["old"], r["new"]] != jobs[r["job"]] or r["initial_frame"] != n * 3 + 1:
            raise ValueError("changed order")
        r["changed"] = r["old"] != r["new"]
        refresh = r["delivered"] and r["changed"] and r["method"] != "hold"
        if (r["retired"] is not None) != refresh or r["frame"] != n * 3 + 1 + int(
            refresh
        ):
            raise ValueError("wrong frame reference")
        if r["terminal_ticket"] != prev_ticket + 1 + int(refresh) or (
            r["delivered"] and r["trigger_ticket"] != prev_ticket + 1
        ):
            raise ValueError("incorrect request stream")
        prev_ticket = r["terminal_ticket"]
        if r["carried"] != (
            r["after"] if refresh and r["method"] in ("carry", "verify") else 0
        ):
            raise ValueError("wrong carried prefix")
        if refresh and r["method"] == "verify":
            if r["checked"] != r["carried"] or not 0 <= r["agreed"] <= r["checked"]:
                raise ValueError("missing verification")
        elif r.get("agreed") is not None:
            raise ValueError("unexpected validation")
        if r["receipts"]["acks"] != 1 + int(r["delivered"]):
            raise ValueError("missing receipt")
        r["overlap"] = [r["trigger_ticket"], r["initial_frame"] + 1] in r["receipts"][
            "during"
        ]
        r["copied"] = r["text"] == labels[r["old"]]
        r["correct"] = r["reason"] == "stop" and r["text"] == labels[r["new"]]

    def median(values):
        return round(statistics.median(values) * 1e3, 2) if values else None

    report = {}
    for method in methods:
        for changed in (False, True):
            subset = [
                r for r in rows if r["method"] == method and r["changed"] == changed
            ]
            report[f"{method}-{'changed' if changed else 'same'}"] = {
                "N": len(subset),
                **{
                    k: sum(r[k] for r in subset)
                    for k in ("correct", "copied", "delivered", "overlap")
                },
                "revoked": sum(r["retired"] is not None for r in subset),
                "verified_tokens": sum(r.get("checked") or 0 for r in subset),
                "match_tokens": sum(r.get("agreed") or 0 for r in subset),
                "retire_ms": median(
                    [r["retired"] for r in subset if r["retired"] is not None]
                ),
                "tail_ms": median(
                    [r["remaining"] for r in subset if r["remaining"] is not None]
                ),
            }
    return report


if __name__ == "__main__":
    if sys.argv[1] == "analyze":
        print(json.dumps(analyze(*sys.argv[2:]), indent=2))
    elif sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        raise ValueError("invalid operation")
