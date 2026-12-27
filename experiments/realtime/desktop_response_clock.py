"""Measure replacement paths from local trace times, never from provider clocks.

Only post-run evidence. The original operator receives no scores, app state or
labels. Cancellation acknowledgement is NOT proof the model finished work.
"""

import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from desktop_audit import ensure
from desktop_baton_replay import checksum, files
from desktop_metrics import distribution


def span(a, b):
    delta = b - a
    ensure(math.isfinite(delta) and delta >= 0, "inverted or invalid time")
    return delta


def inspect(rows):
    edits = {}
    jobs = {}
    cuts = []
    replies = {}
    touches = defaultdict(list)
    planned = defaultdict(list)
    for t, k, p in rows:
        key = p.get("id")
        if k == "input":
            seq = p["seq"]
            if edits:
                previous = max(edits)
                ensure(
                    seq == previous + 1
                    and edits[previous]["received"] <= p["received"],
                    "edit order",
                )
            ensure(p["kind"] in ("draft", "commit", "stop"), "unknown operator event")
            edits[seq] = p
        elif k in ("ask", "prime", "reserve"):
            jobs[key] = (p.get("seq"), k)
            if k == "ask":
                planned[p.get("seq")].append(t)
        elif k == "revision" and p.get("reason") == "text":
            cuts.append((key, t, "text"))
        elif k == "cancel_ack":
            ensure(key not in replies, "duplicate receipt")
            replies[key] = t
        elif k in ("interrupted", "executed") and "physical_events" in p:
            if p["physical_events"]:
                ensure(p["seq"] == jobs[key][0], "wrong revision for input")
                touches[p["seq"]].append((p["first_press"], p["last_press"]))
            if k == "interrupted" and not (p.get("typing_watch") or {}).get("trip"):
                cuts.append((key, t, "actuator"))

    for s, points in touches.items():
        ensure(edits[s]["kind"] == "commit", "draft acted")
        for a, b in points:
            span(edits[s]["received"], a)
            span(a, b)
            if s + 1 in edits:
                span(b, edits[s + 1]["received"])

    marks = []
    following = {}
    for key, t, why in cuts:
        s, op = jobs[key]
        # Some physical withdrawals are due to link loss or a terminal,
        # not a change made by the operator.
        if (
            s is None
            or s not in edits
            or s + 1 not in edits
            or edits[s + 1]["received"] > t
        ):
            ensure(why == "actuator", "text cut without matching edit")
            marks.append({"route": "other", "id": key})
            continue
        current = edits[s]
        origin = edits[s + 1]["received"]
        ensure(op == "prime" or current["kind"] == "commit", "unexpected draft")
        route = "draft" if current["kind"] == "draft" else why
        item = {
            "route": route,
            "id": key,
            "seq": s,
            "into": edits[s + 1]["kind"],
            "recorded": span(origin, t),
        }
        if why == "text":
            span(t, replies[key])
            item["ack"] = span(origin, replies[key])
        elif touches[s]:
            item["margin"] = span(max(b for a, b in touches[s]), origin)
        marks.append(item)
        if route == "draft":
            continue
        # Don't match a pause to an unrelated future request. Several
        # drafts can lead to one confirmation; record that destination once.
        for seq in range(s + 1, max(edits) + 1):
            target = edits[seq]
            if target["kind"] == "stop":
                break
            if target["kind"] != "commit":
                continue
            start = target["received"]
            ensure(seq not in following, "duplicate replacement")
            next_action = {
                "seq": seq,
                "route": route,
                "id": key,
                "confirm": span(origin, start),
            }
            if planned[seq]:
                next_action["dispatch"] = span(start, min(planned[seq]))
            if touches[seq]:
                first = min(a for a, b in touches[seq])
                next_action.update(
                    reaction=span(start, first), total=span(origin, first)
                )
            following[seq] = next_action
            item["to"] = seq
            break
    return marks, list(following.values())


def phases(rows, replacements):
    """Follow the ticket that first physically acted, not an earlier discarded one."""
    commits = {
        p["seq"]: p["received"]
        for _, k, p in rows
        if k == "input" and p["kind"] == "commit"
    }
    asked = {p["id"]: t for t, k, p in rows if k == "ask"}
    replies = {p["id"]: (t, p) for t, k, p in rows if k == "result"}
    by_seq = defaultdict(list)
    for _, k, p in rows:
        if k in ("executed", "interrupted") and p.get("physical_events"):
            by_seq[p["seq"]].append((p["first_press"], p["id"]))
    for row in replacements:
        seq = row["seq"]
        if "reaction" not in row:
            ensure(not by_seq[seq], "missing reaction")
            continue
        first, key = min(by_seq[seq])
        if key not in asked:
            # Reservation or prime without a normal request: not the same clock.
            continue
        seen, answer = replies[key]
        rx = answer["rx"]
        timing = {
            "to_ticket": span(commits[seq], asked[key]),
            "ticket_rx": span(asked[key], rx),
            "rx_check": span(rx, seen),
            "check_input": span(seen, first),
        }
        ensure(
            math.isclose(
                sum(timing.values()), row["reaction"], rel_tol=1e-8, abs_tol=1e-7
            ),
            "unaccounted input time",
        )
        items = answer.get("steps") or []
        if items and {"eval_us", "prefill_us", "eval_count"} <= items[-1].keys():
            final = items[-1]
            timing.update(
                prefill=span(0, final["prefill_us"] / 1e6),
                generate=span(0, final["eval_us"] / 1e6),
            )
            ensure(
                type(final["eval_count"]) is int and final["eval_count"] >= 0,
                "invalid count",
            )
            row["generated"] = final["eval_count"]
        row.update(ticket=key, phases=timing)


def summarize(cases):
    counts = Counter()
    series = defaultdict(list)
    for record in cases.values():
        for cut in record["cuts"]:
            route = cut["route"]
            counts[route] += 1
            for name in ("recorded", "ack", "margin"):
                if name in cut:
                    series[route + "_" + name].append(cut[name])
            if "to" in cut:
                counts[route + "_replacement"] += 1
            elif cut.get("into") == "stop":
                counts[route + "_stop"] += 1
        for target in record["following"]:
            counts["commits"] += 1
            for label, duration in target.get("phases", {}).items():
                series[label].append(duration)
            if "reaction" not in target:
                counts["no_physical_event"] += 1
            for name in ("confirm", "dispatch", "reaction", "total"):
                if name in target:
                    series[name].append(target[name])
                    series[target["route"] + "_" + name].append(target[name])
    return {
        "counts": dict(counts),
        "spans": {k: distribution(v) for k, v in sorted(series.items())},
    }


def audit(catalog):
    catalog = Path(catalog)
    raw = catalog.read_bytes()
    digest = checksum(raw)
    ensure(catalog.name == "catalog-" + digest[:16] + ".json", "wrong catalog")
    index = json.loads(raw)
    cases = {}
    for tag, run in index["runs"].items():
        for name, proof in run["cases"].items():
            if proof["status"] != "verified":
                continue
            if not any(proof["totals"][k] for k in ("cancelled", "interrupted")):
                continue
            folder = catalog.parent / tag / name
            ensure(
                re.fullmatch("xmas[A-Za-z0-9]+", tag)
                and Path(name).name == name
                and name not in (".", "..")
                and folder.resolve().is_relative_to(catalog.parent.resolve()),
                "bad path",
            )
            rows = files(folder, proof)
            marks, following = inspect(rows)
            if marks:
                if following:
                    phases(rows, following)
                cases[tag + "/" + name] = {"cuts": marks, "following": following}
    summary = summarize(cases)
    report = {"catalog": digest, "summary": summary, "cases": cases}
    data = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    path = catalog.with_name("response-clock-" + checksum(data)[:16] + ".json")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    ensure(path.read_bytes() == data, "damaged file")
    return path, summary


if __name__ == "__main__":
    path, summary = audit(sys.argv[1])
    print(path)
    print(json.dumps(summary, sort_keys=True))
