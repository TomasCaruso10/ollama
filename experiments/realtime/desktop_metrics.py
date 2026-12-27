"""Offline cross-check of workstation actions, transport and engine receipts.

No expected actions. Use file states in desktop_review and inspect images for
non-file outcomes after running. Every latency is computed on a single clock.
"""

import collections
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_review import final_state


def distribution(x):
    if not x:
        return {"n": 0}
    values = sorted(x)
    return {
        "n": len(values),
        "p50_ms": round(statistics.median(values) * 1000, 2),
        "p95_ms": round(values[math.ceil(len(values) * 0.95) - 1] * 1000, 2),
        "max_ms": round(values[-1] * 1000, 2),
    }


def window_chunks(q, answer):
    """Portable handoff: no global job ticket inside the nested runner.

    In addition to verify() on the full trace, bind *each* progress row
    to the public envelope and validate the window even on length exits.
    Do not infer a missing ticket from the local observation index.
    """
    from desktop_handoff import public
    from desktop_window import verify_window

    rows = answer["steps"]
    last = rows[-1]
    trail = last.get("baton")
    ensure(
        q["id"] == answer["id"]
        and q["idx"] == answer["idx"]
        and answer["reason"] in ("stop", "length")
        and last.get("finish") == ("eos" if answer["reason"] == "stop" else "length")
        and isinstance(trail, list)
        and len(trail) <= 2,
        "unverified import",
    )
    envelope = public(q, answer["sha"])
    ensure(
        all(
            r.get("adapter") == "mlx"
            and "ticket" not in r
            and r.get("envelope") == envelope
            and r.get("prior") == len(q["past"])
            and r.get("receipt") == q["receipt"]
            and r.get("baton") == trail
            and ("window" not in r or i == len(rows) - 1)
            for i, r in enumerate(rows)
        ),
        "mixed adapter or receipt",
    )
    verify_window(rows, [h for _, _, h in trail] + [answer["sha"]])
    return True


def audit_case(root):
    root = Path(root)
    verified = verify(root)
    blob = (root / "events.jsonl").read_bytes()
    rows = [json.loads(x) for x in blob.splitlines()]
    requests = {}
    results = {}
    first = {}
    progress = collections.defaultdict(list)
    revoked = {}
    ack = {}
    executed = set()
    views = {}
    stats = collections.defaultdict(list)
    totals = collections.Counter()
    totals["camera"] = verified["frames"] + verified["local_only"]
    totals["sent"] = verified["frames"]
    totals["transport_only"] = verified["local_only"]
    totals["stalls"] = verified["stalls"]
    totals["jpeg"] = verified["distinct_jpegs"]
    totals["ack"] = sum(k == "seen" for _, k, _ in rows)
    totals["referenced"] = verified["used_frames"]
    totals["engine_ack"] = verified["engine"].get("receipts", 0)
    totals["during"] = verified["engine"].get("during_generation", 0)
    totals["linked"] = verified["engine"].get("linked_overlap", 0)
    totals["cancelled"] = verified["cancelled"]
    totals["physical"] = verified["physical_events"]
    totals["interrupted"] = verified["interrupted"]
    totals["typed"] = verified["characters_sent"]
    totals["editor_revisions"] = sum(k == "input" for _, k, _ in rows)
    totals["after_cancel"] = verified["after_cancel"]
    totals["queries"] = verified["queries"]
    totals["drafts"] = verified["drafts"]
    for key in ("staged", "retired", "released"):
        totals[key] = verified[key]
    totals["done"] = int(verified["closed"] == "done")
    totals["case_count"] = 1
    totals["visual_revisions"] = verified["scene_revisions"]
    actions = []
    entered = {}
    first_for = {}
    for t, k, p in rows:
        key = p.get("id")
        if k == "frame":
            views[p["idx"]] = (p["sha"], p["captured"])
        elif k == "seen":
            stats["return"].append(p["rx"] - views[p["idx"]][1])
        elif k == "input" and p["kind"] == "commit":
            entered[p["seq"]] = p["received"]
        elif k in ("ask", "prime"):
            requests[key] = (t, p)
            if p.get("parent"):
                prior = p["parent"]
                ensure(
                    prior in revoked and revoked[prior][1] == "scene",
                    "unchanged view revision",
                )
                old = requests[prior][1]
                ensure(
                    all(
                        p[n] == old[n]
                        for n in ("goal", "past", "size", "seq", "partial")
                    ),
                    "changed goal",
                )
                ensure(p["idx"] > old["idx"], "non-monotonic replacement")
        elif k == "first":
            first[key] = t
            stats["first_signal"].append(p["rx"] - requests[key][0])
        elif k == "progress":
            progress[key].append(p["count"])
        elif k == "revision":
            revoked[key] = (t, p.get("reason"))
        elif k == "cancel_ack":
            ack[key] = t
        elif k == "result":
            results[key] = p
            if p.get("route") in ("revise", "fresh"):
                ensure(p["parent"] in revoked, "replacement not journaled")
                totals[p["route"]] += 1
            ensure(
                progress[key] == list(range(2, 2 + len(progress[key]))),
                "skipped signal",
            )
            chunks = p.get("steps", [])
            if chunks and chunks[0].get("chunks") is not None:
                nested = any(
                    "window" in row or row.get("adapter") == "mlx" for row in chunks
                )
                if nested:
                    window_chunks(requests[key][1], p)
                ensure(
                    all(
                        "text" not in r
                        and "message" not in r
                        and "token" not in r
                        and r["step"] == i
                        and (nested or r.get("ticket") == key)
                        for i, r in enumerate(chunks)
                    ),
                    "invalid completion progress",
                )
                if p["reason"] == "stop":
                    ensure(chunks[-1].get("finish") == "eos", "incomplete completion")
            if p.get("reason") == "stop":
                if chunks:
                    terminal = chunks[-1]
                    totals["verified_ids"] += chunks[0].get("provisional", 0)
                    totals["reused_ids"] += chunks[0].get("agreed", 0)
                    totals["sampled"] += terminal.get("eval_count", 0)
                    totals["committed_requests"] += 1
                    if "eval_count" in terminal:
                        if "prefill_us" in terminal:
                            stats["runner_prefill"].append(terminal["prefill_us"] / 1e6)
                            stats["runner_generation"].append(terminal["eval_us"] / 1e6)
                        elif "prompt_eval_duration" in terminal:
                            stats["runner_prefill"].append(
                                terminal["prompt_eval_duration"] / 1e9
                            )
                            stats["runner_generation"].append(
                                terminal["eval_duration"] / 1e9
                            )
                if key not in revoked:
                    stats["complete"].append(p["rx"] - requests[key][0])
            if key in revoked:
                totals["revoked_returned_stop"] += int(p.get("reason") == "stop")
                if p.get("reason") == "cancelled":
                    totals["reported_cancelled"] += 1
        elif k == "execute":
            ensure(key not in revoked, "stale request offered")
            actions.append(p["op"])
            executed.add(key)
        elif k == "executed" or k == "interrupted":
            res = results[key]
            asked, request = requests[key]
            if "wait_frame" in res:
                stats["camera_wait"].append(views[res["check_frame"]][1] - res["rx"])
            if p.get("first_press") is None:
                continue
            pressed = p["first_press"]
            origin = views[res["idx"]][1]
            stats["age"].append(pressed - origin)
            stats["initial_view_age"].append(
                pressed - views[request.get("reserved_idx", res["idx"])][1]
            )
            if "reserved_idx" in request:
                stats["committed_draft"].append(pressed - entered[request["seq"]])
            stats["action"].append(pressed - asked)
            stats["decision_to_press"].append(pressed - res["rx"])
            if "wait_frame" in res:
                observed = views[res["check_frame"]][1]
                ensure(
                    observed >= res["rx"] and pressed > observed,
                    "missing post-response observation",
                )
                stats["verified_view_age"].append(pressed - observed)
            if request["seq"] in entered:
                first_for.setdefault(request["seq"], pressed - entered[request["seq"]])
    ensure(not set(revoked).intersection(executed), "executed a withdrawn proposal")
    stats["first_press"].extend(first_for.values())
    for key, (rev_time, _) in revoked.items():
        stats["cancel_ack"].append(ack[key] - rev_time)
    for label, values in stats.items():
        ensure(
            all(math.isfinite(x) and x >= -0.003 for x in values),
            "invalid clock: " + label,
        )
    totals["commands"] = len(actions)
    totals["nontrivial"] = sum(item not in ("WAIT", "DONE") for item in actions)
    return {
        "case": root.name,
        "hash": hashlib.sha256(blob).hexdigest(),
        "file_check": final_state(root),
        "closed": verified["closed"],
        "active_s": round(rows[-1][0] - rows[0][0], 4),
        "totals": dict(totals),
        "signals": stats,
        "actions": actions,
    }


def bundle(path):
    path = Path(path)
    entries = [audit_case(p.parent) for p in sorted(path.glob("*/events.jsonl"))]
    ensure(entries, "empty run")
    stats = collections.defaultdict(list)
    totals = collections.Counter()
    for item in entries:
        totals.update(item["totals"])
        for label, vals in item.pop("signals").items():
            stats[label].extend(vals)
    return {
        "run": path.name,
        "backend": json.loads((path / "backend.json").read_text()),
        "totals": dict(totals),
        "active_s": round(sum(x["active_s"] for x in entries), 2),
        "times": {k: distribution(v) for k, v in stats.items()},
        "trials": entries,
    }


def main(paths):
    for path in paths:
        report = bundle(path)
        target = Path(str(path) + ".metrics.json")
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

        def p50(k, report=report):
            return report["times"].get(k, {}).get("p50_ms")

        print(
            report["run"],
            "s",
            report["active_s"],
            "outcomes",
            [(r["case"], r["file_check"], r["closed"]) for r in report["trials"][:6]],
            "action",
            p50("action"),
            "newest check",
            p50("verified_view_age"),
            "old",
            report["totals"]["after_cancel"],
        )


if __name__ == "__main__":
    main(sys.argv[1:])
