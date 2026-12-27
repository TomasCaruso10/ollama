"""Change the visual prompt while a real continuation request is in flight.

Bench-only: no actions. Deliberately drain the previous HTTP reply to test
late delivery. Live worker.py also shuts the obsolete connection down.
"""

import base64
import hashlib
import http.client
import json
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bench import OUT, ask, clock, power, server
from continuation import LIMIT, generate_ids
from direct import runnerport
from incremental import eval_request, incremental


def switch(port, original, replacement):
    start = clock()
    sent = threading.Event()
    cancelled = threading.Event()
    events = []
    lock = threading.Lock()

    def log(*a):
        with lock:
            events.append((clock() - start, *a))

    def first(data):
        if not data["previous"]:
            sample = eval_request(port, data)
            log("old_first", sample["token"])
            return sample
        # Signal only AFTER sending the full second request, not on enqueue.
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            c.request(
                "POST",
                "/v1/vision/next",
                json.dumps(data).encode(),
                {"Content-Type": "application/json"},
            )
            log("old_sent", len(data["previous"]))
            sent.set()
            response = c.getresponse()
            sample = json.loads(response.read())
            if response.status != 200:
                raise RuntimeError(response.status)
            log("old_reply", sample["token"])
            return sample
        finally:
            c.close()

    def second(data):
        log("new_send", len(data["previous"]))
        return eval_request(port, data)

    def task():
        try:
            result = generate_ids(
                first, original, LIMIT, lambda: not cancelled.is_set()
            )
            log("old_finished", result["reason"])
            return result
        finally:
            sent.set()

    with ThreadPoolExecutor(max_workers=1) as pool:
        old = pool.submit(task)
        if not sent.wait(45):
            raise TimeoutError("no continuation step")
        with lock:
            cancelled.set()
            events.append((clock() - start, "cancel"))
        new = generate_ids(second, replacement, LIMIT)
        log("new_finished", new["reason"])
        stale = old.result(timeout=45)
    return {"events": events, "old": stale, "new": new}


def run(binary, tag, source):
    data = json.loads((OUT / (source + ".input.json")).read_text())
    for key, value in data["pool"].items():
        assert hashlib.sha256(base64.b64decode(value, validate=True)).hexdigest() == key

    def form(case):
        return incremental([data["pool"][k] for k in case["keys"]], case["question"])

    cases = data["cases"]
    random.Random(997).shuffle(cases)
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        runner = runnerport(tag)
        for i, a in enumerate(cases[:24]):
            if i % 6 == 0 and "AC Power" not in power():
                raise RuntimeError("AC required")
            b = next(
                x
                for x in cases[24:]
                if x["keys"][-1] != a["keys"][-1] and a["question"] != x["question"]
            )
            cases.remove(b)
            result = switch(runner, form(a), form(b))
            result.update(before=a["uid"], after=b["uid"])
            print(json.dumps(result), file=f, flush=True)
    print(power())


def assess(path, reference):
    from audit import stats

    baseline = {
        r["uid"]: r for r in map(json.loads, Path(reference).read_text().splitlines())
    }
    rows = list(map(json.loads, Path(path).read_text().splitlines()))
    assert len(rows) == 24 and len({r["after"] for r in rows}) == 24
    delayed = matched = cancelled = 0
    times = []
    for row in rows:
        a, b = baseline[row["before"]], baseline[row["after"]]
        assert a["keys"][-1] != b["keys"][-1] and a["question"] != b["question"]
        old, new = row["old"], row["new"]
        ev = row["events"]
        assert [t for t, *_ in ev] == sorted(t for t, *_ in ev)
        cancel = next(t for t, k, *_ in ev if k == "cancel")
        sent = [(t, n) for t, k, n in (e for e in ev if e[1] == "new_send")]
        assert [n for _, n in sent] == list(range(len(new["steps"]))) and sent[0][
            0
        ] >= cancel
        begin = [t for t, k, *_ in ev if k == "old_sent"]
        end = [t for t, k, *_ in ev if k == "old_reply"]
        assert len(begin) == len(end)
        late = any(
            start <= cancel <= finish for start, finish in zip(begin, end, strict=True)
        )
        if late:
            assert old["reason"] == "cancelled" and old["text"] is None
            delayed += 1
        if old["reason"] == "cancelled":
            cancelled += 1
        if (
            new["reason"] == b["stepwise"]["reason"] == "stop"
            and new["text"] == b["stepwise"]["text"]
        ):
            matched += 1
        times.append(next(t for t, k, *_ in ev if k == "new_finished") - cancel)
    print(
        "cases",
        len(rows),
        "late",
        delayed,
        "cancelled",
        cancelled,
        "matches uninterrupted",
        matched,
        "replacement ms",
        stats(times),
    )


if __name__ == "__main__":
    if sys.argv[1] == "score":
        assess(*sys.argv[2:])
    else:
        run(*sys.argv[1:])
