"""Counterfactual sensitivity on witnessed gestures in closed records.

This does not estimate task success. The model could respond differently to a
changed frame; count potential *first* refreshes only. Include local-only
frames in a separate column. Causal: stop at the last camera checkpoint.
"""

import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from desktop_audit import ensure
from desktop_baton_replay import checksum, files
from desktop_detail import evidence
from desktop_scene import delta, pixels


def trajectory(frames, at, digest, status, start, end, measure):
    ensure(0 <= start <= end < len(frames) and frames[start][1] == digest, "bad start")
    unique = {}
    hits = {}
    for i in range(start + 1, end + 1):
        sent, sha = frames[i]
        if sha == digest:
            continue
        if sha not in unique:
            unique[sha] = measure(digest, sha)
        n, base, fine = unique[sha]
        if sent:
            if n >= base:
                hits.setdefault("large", i)
            elif n >= 6:
                hits.setdefault("area", i)
                if fine:
                    hits.setdefault("shape", i)
        elif n >= base or fine:
            hits.setdefault("local_only", i)
        if i == end:
            ensure(n == status["changed"], "wrong visible change")
            if n >= base:
                hits["final_large"] = i
            elif n >= 6:
                hits["final_area"] = i
                if fine:
                    hits["final_shape"] = i
    flags = {k: at[v] for k, v in hits.items()}
    return flags


def check(folder, events, case):
    wanted = {entry["id"] for entry in case if entry["status"] == "aligned"}
    frames = []
    indices = {}
    seen = {}
    numbers = []
    for _, k, p in events:
        if k in ("frame", "local_frame"):
            indices[p["idx"]] = len(frames)
            frames.append((k == "frame", p["sha"]))
            numbers.append(p["idx"])
        if k == "result" and p["id"] in wanted:
            seen[p["id"]] = (indices[p["idx"]], p["sha"])
    ensure(set(seen) == wanted, "missing dispatched result")

    @lru_cache(maxsize=12)
    def read(h):
        ensure(re.fullmatch("[0-9a-f]{64}", h), "invalid image hash")
        f = folder / (h + ".jpg")
        ensure(not f.is_symlink(), "unexpected link")
        data = f.read_bytes()
        ensure(checksum(data) == h, "changed JPEG")
        return pixels(data)

    @lru_cache(maxsize=256)
    def measure(x, y):
        prev, new = read(x), read(y)
        n = delta(prev, new)
        base = max(24, round(prev.width * prev.height * 0.00015))
        return n, base, bool(evidence(prev, new, n, base))

    entries = []
    for row in case:
        if row["status"] != "aligned":
            continue
        job = row["id"]
        start, digest = seen[job]
        end = indices[row["witness"]]
        hits = trajectory(frames, numbers, digest, row, start, end, measure)
        entries.append(
            {"job": job, "first": numbers[start], "last": numbers[end], "hits": hits}
        )
    read.cache_clear()
    return entries


def replay(witness):
    file = Path(witness)
    raw = file.read_bytes()
    ensure(file.name == "witness-" + checksum(raw)[:16] + ".json", "wrong archive")
    points = json.loads(raw)
    base = file.parent.resolve()
    rawcat = (base / ("catalog-" + points["catalog"][:16] + ".json")).read_bytes()
    ensure(checksum(rawcat) == points["catalog"], "changed index")
    meta = json.loads(rawcat)
    result = {}
    counts = Counter()
    for key, case in points["cases"].items():
        if not case:
            continue
        tag, name = key.split("/")
        proof = meta["runs"][tag]["cases"][name]
        folder = base / tag / name
        ensure(
            folder.resolve().is_relative_to(base) and proof["status"] == "verified",
            "invalid session",
        )
        events = files(folder, proof)
        if events[0][2].get("detail"):
            counts["detail_omitted"] += 1
            continue
        entries = check(folder, events, case)
        counts["sample"] += len(entries)
        for row in entries:
            counts.update(row["hits"].keys())
            if "local_only" in row["hits"] and not set(row["hits"]).intersection(
                {"shape", "large"}
            ):
                counts["lost_change"] += 1
        if entries:
            result[key] = entries
    payload = {"witness": checksum(raw), "counts": counts, "rows": result}
    out = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    name = base / ("detail-replay-" + checksum(out)[:16] + ".json")
    if not name.exists():
        with name.open("xb") as f:
            f.write(out)
    ensure(name.read_bytes() == out, "changed replay")
    print(name, dict(counts))


if __name__ == "__main__":
    replay(sys.argv[1])
