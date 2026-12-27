"""Matched local completion tests using the original recorded observations.

Restart the wrapper per configuration. Each run sees the identical order,
fixed connection, prompt, history and bytes, and includes the cold prefix.
No task or expected action is given to this benchmark. If splitting a batch
changes output, the benchmark reports that change instead of repairing it.
"""

import base64
import hashlib
import json
import os
import statistics
import sys
import time

from bench import OUT, ask, power, server
from desktop_reactive import turn_payload
from desktop_session import VisualSession
from direct import runnerport


def signature(payload):
    common = {
        k: v
        for k, v in payload.items()
        if k not in ("partition", "measure", "allowance")
    }
    return hashlib.sha256(json.dumps(common, sort_keys=True).encode()).hexdigest()


def receive(link, ticket, sha):
    seen = accepted = False
    chunks = 0
    while True:
        p = link.receive()
        if p["frame"] != ticket:
            raise ValueError("cache probe reference")
        kind = p["event"]
        if kind == "observed" and p["sha256"] == sha and not seen:
            seen = True
            continue
        if not seen or p["id"] != ticket:
            raise ValueError("missing observation")
        if kind == "accepted" and not accepted:
            accepted = True
            continue
        if kind not in ("step", "result") or not accepted:
            raise ValueError("no admission")
        row = p["body"]
        if row["step"] != chunks or not 0 <= chunks <= 38:
            raise ValueError("incorrect stream ordering")
        chunks += 1
        if kind == "step" and not row["finish"] and "message" not in row:
            continue
        if kind != "result" or row["finish"] not in ("eos", "length"):
            raise ValueError("incomplete turn")
        return row


def run(tag, binary, batch, effort, policy, *, only=None, measure=False, allowance=0):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    if policy not in ("original", "before", "both"):
        raise ValueError("unknown partition")
    data = json.loads((OUT / (batch + ".input.json")).read_text())
    os.environ["OLLAMA_NUM_PARALLEL"] = "1"
    with (
        server(binary, tag, 32 << 20) as port,
        (OUT / (tag + ".jsonl")).open("x") as out,
    ):
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(runnerport(tag), endpoint="converse")
        try:
            for ticket, (key, q) in enumerate(data["queries"], 1):
                if only is not None and only != ticket:
                    continue
                raw = data["pool"][key]
                if (
                    hashlib.sha256(base64.b64decode(raw, validate=True)).hexdigest()
                    != key
                ):
                    raise ValueError("observation mismatch")
                if ticket % 20 == 0 and "AC Power" not in power():
                    raise RuntimeError("power disconnected")
                payload = turn_payload(q, effort, allowance=allowance)
                if measure:
                    payload["measure"] = True
                if policy != "original":
                    payload["partition"] = policy
                start = time.monotonic()
                link.send("observe", frame=ticket, payload={"jpeg": raw, "sha256": key})
                link.send("next", frame=ticket, id=ticket, payload=payload)
                event = receive(link, ticket, key)
                elapsed = time.monotonic() - start
                if event.get("work", {}).get("allowance", 0) != allowance:
                    raise ValueError("runner did not apply requested allowance")
                event.update(
                    ticket=ticket,
                    sha=key,
                    prompt=signature(payload),
                    policy=policy,
                    effort=effort,
                    elapsed=elapsed,
                )
                print(json.dumps(event), file=out, flush=True)
        finally:
            link.close()


def measured(tag, binary, batch, effort, policy):
    run(tag, binary, batch, effort, policy, measure=True)


def limited(tag, binary, batch, effort, number):
    run(tag, binary, batch, effort, "original", measure=True, allowance=int(number))


def cold(tag, binary, batch, effort, policy):
    """One disposable process per query, never a special cache switch."""
    src = json.loads((OUT / (batch + ".input.json")).read_text())
    with (OUT / (tag + ".jsonl")).open("x") as out:
        for num in range(1, 1 + len(src["queries"])):
            part = f"{tag}-fresh{num:03d}"
            run(part, binary, batch, effort, policy, only=num)
            row = json.loads((OUT / (part + ".jsonl")).read_text())
            if row["ticket"] != num or row["cached"] != 0:
                raise ValueError("not a fresh process")
            print(json.dumps(row), file=out, flush=True)


def validate(tag, batch):
    expected = json.loads((OUT / (batch + ".input.json")).read_text())
    rows = [json.loads(l) for l in (OUT / (tag + ".jsonl")).read_text().splitlines()]
    for i, (p, (sha, q)) in enumerate(zip(rows, expected["queries"], strict=True), 1):
        if (
            p["ticket"] != i
            or p["sha"] != sha
            or p["prompt"] != signature(turn_payload(q, p["effort"]))
            or not 0 <= p["cached"] < p["tokens"]
            or p["finish"] not in ("length", "eos")
            or ("message" in p) != (p["finish"] == "eos")
            or p["policy"] != rows[0]["policy"]
            or p["effort"] != rows[0]["effort"]
        ):
            raise ValueError("different prompt or no completion")
    return rows


def score(tag, batch):
    rows = validate(tag, batch)
    print(
        tag,
        len(rows),
        "successful completions",
        sum(r["eos"] for r in rows),
        "hit",
        sum(r["cached"] > 0 for r in rows),
        "medians",
        {
            k: round(statistics.median(r[k] for r in rows), 3)
            for k in ("elapsed", "prefill_us", "eval_us", "cached", "eval_count")
        },
    )
    if any("work" in r for r in rows):
        print(workload(rows))


def workload(rows):
    if not rows or any(r.get("work", {}).get("barrier") is not False for r in rows):
        raise ValueError("invalid profiling run")
    result = {}
    for name in ("prepare_us", "queue_us", "vision_graph_us", "encoded", "reused"):
        values = [r["work"][name] for r in rows]
        if any(type(v) is not int or v < 0 for v in values):
            raise ValueError("invalid work counter")
        result[name] = statistics.median(values)
    for i, width in enumerate((2, 3, 4)):
        drafts = hits = count = 0
        for r in rows:
            a = r["work"]["replay"][i]
            n = r["eval_count"]
            if (
                n != a["rounds"] + a["matched"]
                or a["width"] != width
                or not 0 <= a["matched"] <= a["proposed"] <= 4 * a["rounds"]
                or not 0 <= n <= 512
            ):
                raise ValueError("invalid replay counter")
            count += n
            drafts += a["proposed"]
            hits += a["matched"]
        result[f"width{width}"] = {
            "tokens": count,
            "offered": drafts,
            "match": hits,
            "saved_pct_ideal": round(100 * hits / max(1, count), 2),
        }
    return result


def compare(batch, base, *tags):
    original = validate(base, batch)
    for tag in tags:
        rows = validate(tag, batch)
        diffs = []
        savings = []
        for i, (a, b) in enumerate(zip(original, rows, strict=True), 1):
            if (a["sha"], a["prompt"], a["tokens"]) != (
                b["sha"],
                b["prompt"],
                b["tokens"],
            ):
                raise ValueError("mismatched comparison")
            if (a.get("message"), a["finish"]) != (b.get("message"), b["finish"]):
                diffs.append(i)
            savings.append(a["prefill_us"] - b["prefill_us"])
        print(
            tag,
            "ms saved on prefill, paired median",
            round(statistics.median(savings) / 1000, 2),
            "changes",
            len(diffs),
            diffs,
        )


if __name__ == "__main__":
    {
        "run": run,
        "measured": measured,
        "limited": limited,
        "cold": cold,
        "compare": compare,
        "score": score,
    }[sys.argv[1]](*sys.argv[2:])
