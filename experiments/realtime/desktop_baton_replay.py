"""Offline request reconstruction from an immutable desktop catalog.

This never opens a socket and never acts. The effective view (possibly
late-bound) is read at its recorded binding, not assigned an earlier time.
The past is extended only by the log's executed events, not by replies.
The requests are serialized to measure image order and payload size, NOT
the cost of actual model evaluation or a fresh accuracy measurement.
"""

import base64
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from desktop_audit import ensure
from desktop_baton import POLICIES, Baton
from desktop_chat import packet
from desktop_compatible import compatible_request
from desktop_continuity import view
from desktop_scene import delta, pixels


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def files(path, proof):
    blob = (path / "events.jsonl").read_bytes()
    ensure(checksum(blob) == proof["proofs"]["events.jsonl"], "trace has changed")
    return [json.loads(line) for line in blob.splitlines()]


def produce(q, jpeg, stack):
    a = packet(q, jpeg, prior_views=stack)
    b = compatible_request(q, jpeg, a["model"], prior_views=stack)
    raw = json.dumps(a).encode()
    row = json.loads(raw)["messages"][-1]
    bframes = json.loads(json.dumps(b))["messages"][-1]["content"]
    ensure(row["content"] == bframes[-1]["text"], "inconsistent public text")
    ensure(row["images"] == [*stack, jpeg], "payload order")
    ensure(
        [p["image_url"]["url"] for p in bframes[:-1]]
        == ["data:image/jpeg;base64," + s for s in row["images"]],
        "inconsistent translated images",
    )
    return len(raw)


def case(path, rows):
    counters = Counter(sessions=1)
    frames = {}
    cached = {}

    def image(sha):
        if sha not in cached:
            ensure(re.fullmatch("[0-9a-f]{64}", sha), "invalid image digest")
            raw = (path / (sha + ".jpg")).read_bytes()
            ensure(checksum(raw) == sha, "image bytes differ")
            cached[sha] = raw
        return cached[sha]

    effective = {p["id"]: p["idx"] for t, k, p in rows if k == "bound"}
    counters["late_bound"] += len(effective)
    memories = {policy: Baton(policy) for policy in POLICIES}
    stamps = {}
    asks = {}
    selected = {}
    committed = {}
    revoked = set()
    timeline = []
    for _, event, p in rows:
        key = p.get("id")
        if event == "frame":
            frames[p["idx"]] = p["sha"]
            timeline.append((p["captured"], p["sha"]))
        if event == "revision":
            revoked.add(key)
            counters["cancellations"] += 1
        if event == "ask":
            asks[key] = p
        if event == "bound" or event == "ask" and key not in effective:
            src = asks[key]
            prior = committed.get(src["seq"], [])
            q = {**src, "idx": p["idx"], "receipt": prior[-1][0] if prior else 0}
            sha = frames[p["idx"]]
            jpeg = base64.b64encode(image(sha)).decode()
            selected[key] = (q, jpeg)
            stamps[key] = (key, q["idx"], sha)
            counters["requests"] += 1
            for policy, memory in memories.items():
                held = memory.start(q)
                expected = prior[-2:]
                if policy == "anchor" and len(prior) > 2:
                    expected = [prior[0], prior[-1]]
                if policy == "off":
                    expected = []
                ensure(
                    [tuple(v.label()) for v in held] == expected,
                    "different confirmed prefix",
                )
                ensure(not any(v.ticket in revoked for v in held), "cancelled picture")
                for v in held:
                    ensure(
                        checksum(base64.b64decode(v.jpeg, validate=True)) == v.sha,
                        "changed historical bytes",
                    )
                counters[policy + "_with_history"] += int(bool(held))
                counters[policy + "_prior_views"] += len(held)
                counters[policy + "_bytes"] += produce(
                    q, jpeg, tuple(v.jpeg for v in held)
                )
                counters[policy + "_distinct_current"] += sum(
                    v.sha != sha for v in held
                )
        if event == "result" and key in selected:
            q, jpeg = selected[key]
            if key in revoked or key != memories["off"].latest:
                counters["superseded_at_result"] += 1
            else:
                for memory in memories.values():
                    memory.offer(q, jpeg, p)
        if event == "executed":
            ensure(key not in revoked, "revoked key executed")
            committed.setdefault(asks[key]["seq"], []).append(stamps[key])
            counters["completions"] += 1
        if event in ("executed", "interrupted") and p.get("characters_sent"):
            counters["typed"] += 1
            preceding = [sha for t, sha in timeline if t <= p["first_press"]]
            while_pressing = [
                sha for t, sha in timeline if p["first_press"] < t <= p["last_press"]
            ]
            if not preceding or not while_pressing:
                counters["no_typing_sample"] += 1
            else:
                ref = view(pixels(image(preceding[-1])))
                peak = max(
                    delta(ref, view(pixels(image(sha)))) for sha in while_pressing
                )
                counters["typing_cuts_in_samples"] += int(peak >= 1500)
                counters["sampled_attachments"] += 1
    return counters


def run(catalog):
    catalog = Path(catalog)
    raw = catalog.read_bytes()
    digest = checksum(raw)
    ensure(catalog.name == "catalog-" + digest[:16] + ".json", "wrong catalog")
    plan = json.loads(raw)
    records = {}
    totals = Counter()
    for run, entry in plan["runs"].items():
        for name, proof in entry["cases"].items():
            if proof["status"] != "verified":
                continue
            ensure(
                re.fullmatch("xmas[A-Za-z0-9]+", run)
                and re.fullmatch("[A-Za-z0-9_-]+", name),
                "unknown case name",
            )
            path = catalog.parent / run / name
            ensure(
                path.resolve().is_relative_to(catalog.parent.resolve()),
                "invalid location",
            )
            rows = files(path, proof)
            row = case(path, rows)
            records[run + "/" + name] = row
            totals.update(row)
    ensure(totals["sessions"] == plan["sessions"]["verified"], "missing records")
    result = {
        "catalog": digest,
        "simulation": "offline serialization only",
        "totals": totals,
        "cases": records,
    }
    data = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    output = catalog.with_name("baton-replay-" + checksum(data)[:16] + ".json")
    if not output.exists():
        with output.open("xb") as f:
            f.write(data)
    ensure(output.read_bytes() == data, "changed artifact")
    print(output, dict(totals))


if __name__ == "__main__":
    run(*sys.argv[1:])
