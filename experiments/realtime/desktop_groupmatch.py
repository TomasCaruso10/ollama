"""Paired frozen-image comparison of MLX temporal prefill boundaries.

Runner input: only ordered JPEGs, public instruction and screen size. Neither
a logged action nor a label is part of this file's transfer. The second
request is built from the actual first response of that arm. Never executes.
A fresh model process is used per arm, including the same warmup. No dump of
latent tokens. Only public responses, receipts, timings and hashes.
"""

import base64
import hashlib
import json
import random
import statistics
import sys
import time
from pathlib import Path

from bench import OUT, ask, power, server
from desktop_prefix import signature
from desktop_reactive import turn_payload
from desktop_session import VisualSession
from direct import runnerport


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encode(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def build(batch, path):
    from desktop_audit import verify

    views = {}
    seq = []
    local = []
    for source in sorted(Path(path).glob("*/events.jsonl")):
        folder = source.parent
        report = verify(folder)
        require(report["after_cancel"] == 0, "cancelled action")
        rows = [json.loads(line) for line in source.read_text().splitlines()]
        frame = {p["idx"]: p["sha"] for _, k, p in rows if k == "frame"}
        queries = {p["id"]: p for _, k, p in rows if k == "ask"}
        first, second = [
            p for _, k, p in rows if k == "result" and p.get("reason") == "stop"
        ][:2]
        require(
            any(k == "executed" and p["id"] == first["id"] for _, k, p in rows),
            "missing physical receipt",
        )
        a, b = queries[first["id"]], queries[second["id"]]
        require(
            not a["past"]
            and b["past"] == [first["text"]]
            and b["goal"] == a["goal"]
            and not a.get("partial")
            and not b.get("partial"),
            "not a first pair",
        )
        require(
            not second["steps"][-1].get("changes") and a["size"] == b["size"],
            "unexpected second revision",
        )
        indices = [*first["steps"][-1]["changes"], a["idx"], b["idx"]]
        require(
            len(indices) == 4 and sorted(set(indices)) == indices,
            "four observations needed",
        )
        keys = [frame[i] for i in indices]
        for key in keys:
            data = (folder / (key + ".jpg")).read_bytes()
            require(digest(data) == key, "JPEG changed")
            views[key] = base64.b64encode(data).decode()
        seq.append([keys, a["goal"], a["size"]])
        local.append(
            [folder.name, digest(encode(first["text"])), digest(encode(second["text"]))]
        )
    require(len(seq) == 6, "missing case")
    data = {"images": views, "seq": seq}
    validate(data)
    with (OUT / "xmas" / (batch + ".in.json")).open("xb") as f:
        f.write(encode(data))
    with (OUT / "xmas" / (batch + ".labels.json")).open("xb") as f:
        f.write(encode(local))
    print(len(seq), len(views), digest(encode(data)))


def validate(data):
    require(
        set(data) == {"images", "seq"} and len(data["seq"]) == 6, "experiment shape"
    )
    require(
        set(data["images"]) == {k for keys, _, _ in data["seq"] for k in keys},
        "foreign image",
    )
    for key, raw in data["images"].items():
        require(digest(base64.b64decode(raw, validate=True)) == key, "tampered JPEG")
    for keys, goal, size in data["seq"]:
        require(
            len(keys) == 4 and size == [800, 600] and type(goal) is str and goal,
            "missing sequence",
        )


def payload(goal, size, past, mode, scope, after):
    require(mode in ("history", "grouped"), "unknown arm")
    req = turn_payload({"size": size, "goal": goal, "past": past}, "minimal")
    return dict(
        req, changes=2, depth=2, anchor=True, partition=mode, scope=scope, after=after
    )


def observation(link, n, key, data):
    link.send("observe", frame=n, payload={"sha256": key, "jpeg": data["images"][key]})


def complete(link, start, keys, prompt, images):
    # Submit revisions without waiting for model latency. One immutable prompt;
    # every retired proposal is verified even if its worker never ran.
    t0 = time.monotonic()
    for k, key in enumerate(keys, start):
        observation(link, k, key, images)
        if k == start:
            link.send("next", id=k, frame=k, payload=prompt)
        else:
            link.send("revise", id=k, frame=k, parent=k - 1)
    final = start + len(keys) - 1
    seen, live, retired = [], set(), []
    steps = 0
    while True:
        pkt = link.receive()
        op, num, frame = pkt["event"], pkt.get("id"), pkt["frame"]
        require(start <= frame <= final, "foreign frame")
        if op == "observed":
            require(
                frame == start + len(seen) and pkt["sha256"] == keys[frame - start],
                "receipt",
            )
            seen.append(frame)
            continue
        require(num == frame, "ticket order")
        if op == "accepted":
            require(
                frame in seen and frame not in live and frame not in retired,
                "acceptance",
            )
            live.add(frame)
        elif op == "discard":
            require(
                frame in live and frame != final and "body" not in pkt, "retirement"
            )
            live.remove(frame)
            retired.append(frame)
        else:
            require(frame in live and op in ("step", "result"), "expired output")
            body = pkt["body"]
            if op == "step":
                require(
                    "message" not in body and not body["finish"], "premature output"
                )
                steps += int(frame == final)
                continue
            require(
                steps == body["step"]
                and live == {final}
                and retired == list(range(start, final))
                and len(seen) == len(keys),
                "incomplete",
            )
            require(
                body["finish"] in ("eos", "length")
                and body["eos"] == (body["finish"] == "eos"),
                "invalid termination",
            )
            require(
                body["changes"] == retired
                and body["memory"]
                == ([[start - 1, start - 1]] if prompt["after"] else []),
                "missing context",
            )
            group = prompt["partition"] == "grouped" and bool(prompt["after"])
            require(
                body.get("view_groups") == ([3, 1, 0] if group else None),
                "wrong grouping",
            )
            if prompt["after"]:
                require(body["earlier"] == [start - 3, start - 2], "lost transition")
            keep = (
                "finish",
                "message",
                "tokens",
                "cached",
                "eval_count",
                "prefill_us",
                "eval_us",
                "elapsed_us",
                "history_ends",
                "view_groups",
                "changes",
                "earlier",
                "memory",
            )
            return {
                "record": {k: body[k] for k in keep if k in body},
                "prompt": signature(prompt),
                "views": keys,
                "elapsed": time.monotonic() - t0,
            }


def schedule(order):
    positions = list(range(6))
    random.Random(int(order)).shuffle(positions)
    return positions


def trial(link, images, order, mode, write):
    require(link.can_forget, "session lacks logical reset")
    first = 1
    for index in schedule(order):
        require("AC Power" in power(), "AC required")
        link.send("forget")
        ack = link.receive()
        require(
            ack["event"] == "forgotten"
            and ack.get("id", 0) == ack.get("frame", 0) == first - 1,
            "barrier",
        )
        keys, goal, size = images["seq"][index]
        source = digest(encode([keys, goal, size]))
        p = payload(goal, size, [], mode, source, 0)
        a = complete(link, first, keys[:3], p, images)
        first += 3
        rows = [a]
        r = a["record"]
        if r["finish"] == "eos" and isinstance(r.get("message"), str):
            p = payload(goal, size, [r["message"]], mode, source, first - 1)
            b = complete(link, first, keys[3:], p, images)
            require(
                b["record"]["history_ends"] == [r["tokens"], 0], "incorrect boundary"
            )
            rows.append(b)
            first += 1
        write(index, source, rows)


def run(tag, binary, batch, order, mode):
    raw = (OUT / "xmas" / (batch + ".in.json")).read_bytes()
    data = json.loads(raw)
    validate(data)
    require("AC Power" in power(), "AC required")
    with (
        (OUT / "xmas" / (tag + ".matched.jsonl")).open("xb") as out,
        server(binary, tag, 32 << 20) as api,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        link = VisualSession(runnerport(tag), endpoint="converse", timeout=100)

        def write(i, src, rows):
            out.write(
                encode(
                    {
                        "source": src,
                        "batch": digest(raw),
                        "mode": mode,
                        "binary": binary,
                        "index": i,
                        "order": int(order),
                        "turns": rows,
                    }
                )
                + b"\n"
            )
            out.flush()

        try:
            trial(link, data, order, mode, write)
        except BaseException:
            link.close(abort=True)
            raise
        else:
            link.close()
    print(tag, digest((OUT / "xmas" / (tag + ".matched.jsonl")).read_bytes()))


def table(tag, batch):
    raw = (OUT / "xmas" / (batch + ".in.json")).read_bytes()
    labels = json.loads((OUT / "xmas" / (batch + ".labels.json")).read_bytes())
    inputs = json.loads(raw)
    validate(inputs)
    data = [
        json.loads(line)
        for line in (OUT / "xmas" / (tag + ".matched.jsonl")).read_text().splitlines()
    ]
    first = data[0]
    order = first["order"]
    require(
        [row["index"] for row in data] == schedule(order), "missing or reordered result"
    )
    cursor = 1
    for row in data:
        i = row["index"]
        item = inputs["seq"][i]
        keys, goal, size = item
        require(
            row["batch"] == digest(raw)
            and row["source"] == digest(encode(item))
            and all(row[k] == first[k] for k in ("order", "binary", "mode")),
            "input mismatch",
        )
        turns = row["turns"]
        a = turns[0]["record"]
        require(len(turns) == 1 + int(a["finish"] == "eos"), "missing continuation")
        for num, t in enumerate(turns):
            expected = payload(
                goal,
                size,
                [a["message"]] if num else [],
                row["mode"],
                row["source"],
                cursor - 1 if num else 0,
            )
            require(
                signature(expected) == t["prompt"]
                and t["views"] == (keys[3:] if num else keys[:3]),
                "unpaired prompts",
            )
            e = t["record"]
            require(
                0 <= e["cached"] < e["tokens"]
                and min(e["prefill_us"], e["eval_us"]) >= 0,
                "invalid counters",
            )
            require(
                e["changes"] == ([] if num else [cursor, cursor + 1])
                and e["memory"] == ([[cursor - 1, cursor - 1]] if num else []),
                "invalid views",
            )
            if num:
                require(
                    e["history_ends"] == [a["tokens"], 0]
                    and e["earlier"] == [cursor - 3, cursor - 2],
                    "invalid earlier",
                )
                require(
                    e.get("view_groups")
                    == ([3, 1, 0] if row["mode"] == "grouped" else None),
                    "partition changed",
                )
            cursor += len(t["views"])
        row["matches_recording"] = digest(encode(a.get("message"))) == labels[i][1]
    return data


def compare(batch, *tags):
    require(len(tags) > 0 and len(tags) % 2 == 0, "pairs missing")
    records = []
    summary = {
        "cases": 0,
        "same_first": 0,
        "identical_inputs": 0,
        "aligned_recording": 0,
    }
    for left, right in zip(tags[::2], tags[1::2], strict=True):
        u, g = table(left, batch), table(right, batch)
        for old, new in zip(u, g, strict=True):
            require(
                old["mode"] == "history"
                and new["mode"] == "grouped"
                and all(
                    old[k] == new[k]
                    for k in ("order", "source", "binary", "batch", "index")
                ),
                "mismatched conditions",
            )
            summary["cases"] += 1
            if old["turns"][0]["record"].get("message") != new["turns"][0][
                "record"
            ].get("message"):
                continue
            summary["same_first"] += 1
            if len(old["turns"]) != 2 or len(new["turns"]) != 2:
                continue
            a, b = [r["turns"][1] for r in (old, new)]
            require(
                a["prompt"] == b["prompt"] and a["views"] == b["views"],
                "second shot changed",
            )
            summary["identical_inputs"] += 1
            summary["aligned_recording"] += int(old["matches_recording"])
            records.append([a["record"], b["record"]])
    if records:
        summary["same_second"] = sum(
            (a.get("message"), a["finish"]) == (b.get("message"), b["finish"])
            for a, b in records
        )
        summary["median_delta_ms"] = round(
            statistics.median(
                (b["prefill_us"] - a["prefill_us"]) / 1000 for a, b in records
            ),
            2,
        )
        for i, mode in enumerate(("history", "grouped")):
            group = [pair[i] for pair in records]
            summary[mode] = {
                "hits": sum(x["cached"] > 0 for x in group),
                "cached": sum(x["cached"] for x in group),
                "input": sum(x["tokens"] for x in group),
                **{
                    key: round(statistics.median(x[key] for x in group) / 1000, 2)
                    for key in ("prefill_us", "eval_us", "elapsed_us")
                },
            }
    print(summary)
    return summary


if __name__ == "__main__":
    {"build": build, "run": run, "compare": compare}[sys.argv[1]](*sys.argv[2:])
