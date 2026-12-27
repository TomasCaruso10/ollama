"""Post-run camera audit. No screen or actuator access.

Clock A: observation the decision consumed -> first input. Clock B: final
unchanged-screen witness -> first input. A witness is not a model evaluation
and does not prove which window had focus or whether the action was right.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from desktop_audit import ensure
from desktop_baton_replay import checksum, files
from desktop_metrics import distribution
from desktop_scene import delta, pixels


def inspect(rows, read):
    detail = False
    frames = {}
    decisions = {}
    starts = {}
    current = None
    records = []
    for t, event, p in rows:
        key = p.get("id")
        if event == "goal":
            detail = p.get("detail", False)
            ensure(type(detail) is bool, "unexpected change sensitivity")
        if event == "frame":
            current = p["idx"]
            frames[current] = (p["captured"], p["sha"])
        if event == "result":
            decisions[key] = (t, p, current)
        if event == "execute":
            starts[key] = t
        if event not in ("executed", "interrupted") or not p.get("physical_events"):
            continue
        when = p["first_press"]
        seen, proposal, latest = decisions[key]
        rx = proposal["rx"]
        idx = proposal["idx"]
        frame_at, source = frames[idx]
        witness = proposal.get("check_frame")
        ensure(
            source == proposal["sha"]
            and frame_at <= rx <= seen <= starts[key] <= when <= t,
            "wrong timeline",
        )
        status = "unchecked"
        change = None
        threshold = None
        aligned = None
        viewed = frames[latest][0]
        same = None
        if witness is not None:
            end, jpeg = frames[witness]
            same = jpeg == source
            ensure(
                idx <= proposal["wait_frame"] < witness
                and witness == latest
                and end <= seen,
                "inconsistent camera checkpoint",
            )
            a, b = map(read, (source, jpeg))
            change = delta(a, b)
            threshold = max(24, round(a.width * a.height * 0.00015))
            if detail and change < threshold:
                from desktop_detail import evidence

                threshold = evidence(a, b, change, threshold).get(
                    "threshold", threshold
                )
            aligned = change < threshold
            status = (
                "premature" if end < rx else ("different" if not aligned else "aligned")
            )
            viewed = end
        records.append(
            {
                "id": key,
                "seq": p["seq"],
                "witness": witness,
                "status": status,
                "current": aligned,
                "identical": same,
                "changed": change,
                "threshold": threshold,
                "model_age": when - frame_at,
                "screen_age": when - viewed,
                "recheck": viewed - rx,
                "physical_start": when - starts[key],
                "proposal_latency": rx - frame_at,
            }
        )
    return records


def audit(catalog):
    catalog = Path(catalog)
    raw = catalog.read_bytes()
    digest = checksum(raw)
    ensure(catalog.name == "catalog-" + digest[:16] + ".json", "wrong catalog")
    meta = json.loads(raw)
    details = {}
    status = Counter()
    signals = defaultdict(list)
    groups = Counter()
    for tag, entry in meta["runs"].items():
        for name, proof in entry["cases"].items():
            if proof["status"] != "verified":
                continue
            base = catalog.parent / tag / name
            ensure(
                base.resolve().is_relative_to(catalog.parent.resolve()), "bad location"
            )

            def read(sha, source=base):
                ensure(re.fullmatch("[a-f0-9]{64}", sha), "invalid digest")
                data = (source / (sha + ".jpg")).read_bytes()
                ensure(checksum(data) == sha, "frame mismatch")
                return pixels(data)

            sample = inspect(files(base, proof), read)
            details[tag + "/" + name] = sample
            for row in sample:
                status[row["status"]] += 1
                if row["status"] == "aligned":
                    groups[
                        "same_bytes" if row["identical"] else "within_tolerance"
                    ] += 1
                    for label in (
                        "model_age",
                        "screen_age",
                        "recheck",
                        "physical_start",
                        "proposal_latency",
                    ):
                        signals[label].append(row[label])
    summary = {
        "cases": len(details),
        "actions": sum(status.values()),
        "status": status,
        "groups": groups,
        "aligned_signals": {
            name: distribution(values) for name, values in signals.items()
        },
    }
    output = {"catalog": digest, "summary": summary, "cases": details}
    data = json.dumps(output, sort_keys=True, separators=(",", ":")).encode()
    filename = catalog.with_name("witness-" + checksum(data)[:16] + ".json")
    if not filename.exists():
        with filename.open("xb") as f:
            f.write(data)
    ensure(filename.read_bytes() == data, "artifact changed")
    print(filename, summary)
    for name, rows in details.items():
        for r in rows:
            if r["status"] not in ("unchecked", "aligned"):
                print(name, r["id"], r["status"], r["changed"], r["threshold"])


if __name__ == "__main__":
    audit(sys.argv[1])
