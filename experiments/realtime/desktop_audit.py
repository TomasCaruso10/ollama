"""Post-run integrity only. No X access, model calls or online control."""

import hashlib
import itertools
import json
import statistics
import sys
from pathlib import Path

from desktop_actions import parse


def ensure(condition, msg):
    if not condition:
        raise ValueError(msg)


def check_changes(key, event, queries, results, revoked):
    last = event["steps"][-1]
    if "changes" not in last:
        ensure("view_groups" not in last, "orphan revision groups")
        ensure("earlier" not in last, "orphan earlier views")
        return
    claimed = last["changes"]
    ensure(isinstance(claimed, list) and len(claimed) <= 2, "too many changes")
    _, task = queries[key]
    child = task
    ticket = key
    for frame in reversed(claimed):
        parent = child.get("parent")
        ensure(
            parent in revoked and parent in queries and parent < ticket,
            "unrelated frame",
        )
        previous = queries[parent][1]
        ensure(
            event.get("route") == "revise"
            and previous["idx"] == frame < child["idx"]
            and all(
                previous.get(k) == child.get(k)
                for k in ("seq", "goal", "past", "partial", "size")
            ),
            "wrong revision",
        )
        child, ticket = previous, parent
    memory = event["steps"][0].get("memory", [])
    if memory:
        ensure(
            len(memory) == 1
            or (len(memory) == 2 and event["steps"][0].get("anchor") is True),
            "unbounded changes history",
        )
        prev_frame = 0
        prev_views = []
        widths = []
        for prior, frame in memory:
            ensure(prior in results and frame > prev_frame, "missing earlier event")
            before = results[prior][1]["steps"][-1]
            ensure(
                "changes" in before
                and all(prev_frame < old < frame for old in before["changes"]),
                "noncausal memory",
            )
            prev_views.extend(before["changes"])
            widths.append(1 + len(before["changes"]))
            prev_frame = frame
        if "view_groups" in last:
            widths += [len(claimed) + 1] + [0] * (2 - len(memory))
            ensure(last["view_groups"] == widths, "wrong revision groups")
        ensure(
            prev_frame < min([task["idx"], *claimed])
            and last.get("earlier") == prev_views,
            "wrong carried views",
        )
    else:
        ensure("view_groups" not in last, "unacknowledged groups")
        ensure("earlier" not in last, "unacknowledged carry")


def check_revision(a, b, p, detail, count):
    threshold = max(24, round(a.width * a.height * 0.00015))
    expected = {}
    if detail and count < threshold:
        from desktop_detail import evidence

        expected = evidence(a, b, count, threshold)
    ensure(
        count == p["changed"]
        and count >= p["threshold"]
        and p["threshold"] == expected.get("threshold", threshold)
        and p.get("shape") == expected.get("shape"),
        "bad visual revision",
    )


def verify(path):
    data = [json.loads(row) for row in (path / "events.jsonl").read_text().splitlines()]
    ensure(data and data[0][1] == "goal" and data[-1][1] == "end", "incomplete")
    seen = set()
    preview = {}
    engine = {}
    origins = {}
    checks = set()
    frames = {}
    local_frames = 0
    gaps = 0
    visual_updates = 0
    armed = None
    wakes = 0
    idle_seq = None
    offline = False
    queries = {}
    primes = set()
    staged = {}
    withdrawn = set()
    retired = set()
    released = set()
    prepared_drafts = []
    cancelled = set()
    ack = set()
    discarded = set()
    executed = []
    issued = []
    results = {}
    first = {}
    bound = {}
    prefix_hits = []
    tail = []
    latency = []
    ages = []
    last = -1
    history = []
    reported = {}
    uses_dialogue = any(
        "turns" in msg for _, event, msg in data if event in ("reserve", "ask")
    )
    partial = []
    confirmed = []
    current = None
    seq = 0
    committed = True
    interrupted = set()
    typing_cuts = set()
    journal_start = 0
    targets = None
    orient = data[0][2].get("orient", False)
    review = None
    if data[0][2].get("reflect"):
        from desktop_reflect import Review

        review = Review()
    goal = data[0][2]["goal"]
    detail = data[0][2].get("detail", False)
    ensure(type(detail) is bool, "invalid observation mode")
    starts = {p["seq"]: p["received"] for t, k, p in data if k == "input"}
    presses = 0
    characters = 0
    for t, event, p in data:
        ensure(t >= last, "time reversal")
        last = t
        key = p.get("id")
        if uses_dialogue and event in ("ask", "reserve"):
            preceding = [v for seq_id, v in reported.items() if seq_id < p["seq"]]
            ensure(p.get("turns") == preceding[-3:], "unexpected dialogue context")
        if event in ("interrupted", "executed") and "physical_events" in p:
            n = p["seq"]
            ensure(n == queries[key][1]["seq"] and n in starts, "stale permit")
            if "typing_watch" in p:
                from desktop_continuity import verify_trace

                issued_action = parse(results[key][1]["text"], queries[key][1]["size"])
                ensure(issued_action.op == "TYPE", "non-typing watch")
                verify_trace(p, len(issued_action.args[0]), event == "executed", t)
                if p["typing_watch"]["trip"] is not None:
                    typing_cuts.add(n)
            if p["physical_events"]:
                ensure(
                    starts[n] <= p["first_press"] <= p["last_press"] <= t, "input time"
                )
                ensure(
                    n + 1 not in starts or p["last_press"] <= starts[n + 1],
                    "physical event after edit",
                )
            else:
                ensure(
                    p["first_press"] is None and p["last_press"] is None, "phantom key"
                )
            presses += p["physical_events"]
            characters += p["characters_sent"]
        if event == "local_frame":
            local_frames += 1
            sha = p["sha"]
            ensure(
                p["idx"] == f"L{local_frames}" and p["outstanding"] > 0,
                "bad local frame",
            )
            ensure(
                len(sha) == 64 and set(sha) <= set("0123456789abcdef"),
                "invalid local hash",
            )
            if sha not in checks:
                ensure(
                    hashlib.sha256((path / (sha + ".jpg")).read_bytes()).hexdigest()
                    == sha,
                    "local jpeg mismatch",
                )
                checks.add(sha)
        elif event == "stalled":
            armed = None
            ensure(not offline, "duplicate stall")
            gaps += 1
            cut = t
            offline = True
        elif event == "resumed":
            ensure(
                offline and p["proof"] >= cut - 0.003, "recovery without fresh input"
            )
            offline = False
        elif event == "frame":
            idx = p["idx"]
            if frames:
                ensure(idx == next(reversed(frames)) + 1, "dropped frame")
            sha = p["sha"]
            ensure(
                len(sha) == 64 and set(sha) <= set("0123456789abcdef"), "invalid hash"
            )
            if sha not in checks:
                ensure(
                    hashlib.sha256((path / (sha + ".jpg")).read_bytes()).hexdigest()
                    == sha,
                    "jpeg mismatch",
                )
                checks.add(sha)
            if p["repeat"]:
                ensure(frames and sha == frames[idx - 1][0], "false repeat")
            frames[idx] = (sha, p["captured"])
        elif event == "seen":
            ensure(
                p["idx"] not in seen and frames[p["idx"]][0] == p["sha"],
                "invalid acknowledgement",
            )
            seen.add(p["idx"])
        elif event == "input":
            armed = None
            idle_seq = None
            ensure(p["seq"] == seq + 1, "invalid input order")
            seq = p["seq"]
            goal = p["text"]
            committed = p["kind"] == "commit"
        elif event == "reserve":
            ensure(
                not offline
                and not committed
                and p["seq"] == seq
                and key not in staged
                and key not in queries
                and current is None
                and p["goal"] == goal
                and goal.strip()
                and p["past"] == history
                and p["partial"] == partial
                and p["idx"] == next(reversed(frames))
                and p["sha"] == frames[p["idx"]][0],
                "invalid preview",
            )
            staged[key] = p
        elif event == "withdraw":
            ensure(
                key in staged and key not in withdrawn and key not in released,
                "invalid withdrawal",
            )
            withdrawn.add(key)
        elif event == "retired":
            ensure(
                key in withdrawn
                and key not in retired
                and p["idx"] == staged[key]["idx"],
                "incorrect retirement",
            )
            retired.add(key)
        elif event in ("ask", "prime"):
            ensure(idle_seq is None, "unprompted wake")
            ensure(p.get("targets") == targets, "incorrect visual memory")
            ensure(
                p.get("review") == (review.pending if review else None),
                "wrong review feedback",
            )
            if "receipt" in p:
                prior_id = (
                    executed[-1]
                    if executed and queries[executed[-1]][1]["seq"] == seq
                    else 0
                )
                ensure(
                    type(p["receipt"]) is int and p["receipt"] == prior_id,
                    "wrong delivery receipt",
                )
            if key in staged or "reserved_idx" in p:
                reserve = staged[key]
                a, b = reserve["idx"], p["idx"]
                ensure(
                    key not in withdrawn
                    and key not in released
                    and event == "ask"
                    and p["reserved_idx"] == a
                    and p["seq"] == reserve["seq"] + 1
                    and b > a
                    and b == next(reversed(frames))
                    and frames[b][1] >= starts[seq]
                    and all(frames[i][0] == reserve["sha"] for i in range(a, b + 1))
                    and p.get("turns") == reserve.get("turns")
                    and all(
                        p[k] == reserve[k] for k in ("goal", "size", "partial", "past")
                    ),
                    "committing a changed draft",
                )
                released.add(key)
            ensure(not offline, "work from disconnected scene")
            if "partial" in p:
                ensure(p["partial"] == partial, "incorrect partial input history")
            ensure(
                committed == (event == "ask") and p.get("seq", 0) == seq,
                "draft or stale input",
            )
            ensure((event == "prime") == bool(p.get("draft")), "wrong stage")
            if event == "prime":
                ensure(goal and goal.strip(), "empty draft")
                primes.add(key)
            ensure(p["idx"] in frames and key not in queries, "duplicate request")
            ensure(
                current is None and p["goal"] == goal and p["past"] == history,
                "stale input",
            )
            queries[key] = (t, p)
            current = key
        elif event == "bound":
            ensure(key not in primes, "bound image to a draft")
            ensure(
                key in queries
                and key not in first
                and key not in results
                and key not in bound,
                "invalid bind",
            )
            ensure(
                p["idx"] > queries[key][1]["idx"] and frames[p["idx"]][0] == p["sha"],
                "wrong bound view",
            )
            ensure(
                p["prepared"] < p["arrived"] and p["prefill"]["tokens"] > 0,
                "early second view",
            )
            ensure(
                not set(p["prefill"]).intersection(("token", "message", "text")),
                "early sampling",
            )
            bound[key] = p
        elif event == "first":
            ensure(key not in primes, "draft produced token")
            ensure(
                key not in first and key in queries, "unknown or duplicate first token"
            )
            first[key] = t
            ensure(
                p["idx"] == bound.get(key, queries[key][1])["idx"],
                "wrong first-token view",
            )
            origins[key] = p.get("local")
        elif event == "progress":
            ensure(
                key in first
                and key not in results
                and 1 < p["count"] <= 128
                and p["idx"] == queries[key][1]["idx"],
                "unexpected provisional progress",
            )
        elif event == "revision":
            ensure(current == key, "cancelled inactive request")
            if p.get("reason") == "scene":
                from desktop_scene import delta, pixels

                old, latest = p["origin"], p["new"]
                ensure(
                    queries[key][1]["idx"] == old and latest > old and latest in frames,
                    "wrong visual revision",
                )
                a, b = (
                    pixels((path / (frames[i][0] + ".jpg")).read_bytes())
                    for i in (old, latest)
                )
                check_revision(a, b, p, detail, delta(a, b))
                visual_updates += 1
            cancelled.add(key)
            goal = p["goal"]
            current = None
        elif event == "cancel_ack":
            ensure(
                key in cancelled and key not in ack, "incorrect cancel acknowledgement"
            )
            ack.add(key)
        elif event == "result":
            if key in released:
                ensure(p.get("route") == "held", "unproven reservation")
            else:
                ensure(p.get("route") != "held", "unstaged proposal")
            begin, q = queries[key]
            if key in primes:
                ensure(
                    p["reason"] in ("cancelled", "prepared")
                    and p.get("text") is None
                    and not p.get("steps"),
                    "generation from draft",
                )
                if p["reason"] == "prepared":
                    stage = p["stage"]
                    ensure(
                        stage.get("text_prefix")
                        and stage["tokens"] > 0
                        and not {"message", "text", "token", "finish"}.intersection(
                            stage
                        ),
                        "not a text prefill",
                    )
                    prepared_drafts.append([stage["tokens"], stage["cached"]])
                if key not in cancelled:
                    ensure(
                        p["reason"] == "prepared" and current == key,
                        "unrequested cancellation",
                    )
                    current = None
            else:
                ensure(p["reason"] != "prepared", "unexpected draft")
            ensure(key not in results and t >= begin, "result out of order")
            if "idx" in p:
                ensure(
                    bound.get(key, q)["idx"] == p["idx"]
                    and frames[p["idx"]][0] == p["sha"],
                    "wrong source",
                )
            if p["reason"] == "stop":
                ensure(
                    isinstance(p["text"], str) and key in first and p["steps"],
                    "incomplete token stream",
                )
                if key in bound:
                    pre = bound[key]["prefill"]
                    prefix_hits.append(p["steps"][0]["cached"] >= pre["tokens"])
                    tail.append(p["local"] - bound[key]["arrived"])
                if "memory" in p["steps"][0]:
                    used = p["steps"][0]["memory"]
                    ensure(len(used) <= 2, "unbounded memory")
                    for j, (prior, frame) in enumerate(reversed(used), 1):
                        before = queries[prior][1]
                        pos = len(executed) - j
                        if j == 2 and p["steps"][0].get("anchor") is True:
                            while pos > journal_start and all(
                                queries[executed[pos - 1]][1].get(k) == q.get(k)
                                for k in ("seq", "goal", "size", "partial")
                            ):
                                pos -= 1
                        ensure(
                            journal_start <= pos < len(executed)
                            and prior == executed[pos]
                            and prior < key
                            and before["seq"] == q["seq"]
                            and before["goal"] == q["goal"]
                            and before["idx"] == frame < q["idx"]
                            and before.get("partial") == q.get("partial")
                            and before["past"] == q["past"][:pos]
                            and results[prior][1]["text"] == q["past"][pos],
                            "unconfirmed history item",
                        )
                final = p["steps"][-1]
                if final.get("adapter") == "mlx" or "window" in final:
                    from desktop_window import verify_transfer

                    verify_transfer(key, p, queries, frames, executed, cancelled)
                else:
                    check_changes(key, p, queries, results, cancelled)
            results[key] = (t, p)
        elif event == "discard":
            ensure(
                key in results and key in cancelled and key not in discarded,
                "invalid discard",
            )
            discarded.add(key)
        elif event == "orientation":
            from desktop_reflect import valid_card

            ensure(
                orient
                and targets is None
                and review
                and current == key
                and key in results
                and not issued
                and not history
                and key not in cancelled
                and key not in primes
                and results[key][1]["reason"] == "stop"
                and valid_card(results[key][1]["text"]),
                "invalid orientation",
            )
            targets = results[key][1]["text"]
            review.pending = None
            current = None
        elif event == "reconsider":
            ensure(
                review
                and key == current
                and key in results
                and key not in cancelled
                and key not in issued
                and key not in primes,
                "ineligible review",
            )
            journal_start = len(executed)
            status = review.inspect(results[key][1], queries[key][1]["size"])
            ensure(status and status == p["review"], "unsupported review")
            current = None
        elif event == "execute":
            ensure(
                not orient
                or targets is not None
                and queries[key][1].get("targets") == targets,
                "orientation cannot act",
            )
            if review:
                review.pending = None
            ensure(key not in primes, "actuation from draft")
            ensure(
                key == current and key not in cancelled and key not in issued,
                "stale or duplicate execution",
            )
            when, r = results[key]
            if "wait_frame" in r:
                i, j = r["wait_frame"], r["check_frame"]
                ensure(
                    i in frames
                    and j in frames
                    and j > i
                    and frames[j][1] >= r["rx"]
                    and t >= frames[j][1],
                    "input did not wait for the camera",
                )
                confirmed.append(when - r["rx"])
            start, q = queries[key]
            ensure(r["reason"] == "stop" and t >= when, "incomplete command")
            a = parse(r["text"], q["size"])
            args = list(a.args)
            if a.op in ("DRAG", "CLICK", "RIGHT", "DOUBLE", "MOVE"):
                args = [
                    v * (800, 600)[i % 2] // q["size"][i % 2]
                    for i, v in enumerate(args)
                ]
            ensure(p["op"] == a.op and p["args"] == args, "not literal")
            issued.append(key)
            if a.op not in ("DONE", "WAIT"):
                latency.append(t - start)
                ages.append(t - frames[bound.get(key, q)["idx"]][1])
        elif event == "superseded":
            ensure(
                current == key and key in results and key not in issued, "late action"
            )
            current = None
        elif event == "interrupted":
            if p.get("physical_events"):
                original = parse(results[key][1]["text"], queries[key][1]["size"])
                fact = {
                    "after": len(history),
                    "op": original.op,
                    "events": p["physical_events"],
                }
                if original.op == "TYPE":
                    n = p["characters_sent"]
                    ensure(
                        0 <= n <= len(original.args[0]),
                        "invalid number of emitted characters",
                    )
                    fact["sent"] = original.args[0][:n]
                partial.append(fact)
            ensure(current == key and issued == executed + [key], "stop without action")
            interrupted.add(key)
            issued.pop()
            current = None
        elif event == "executed":
            ensure(current == key and issued == executed + [key], "execution mismatch")
            executed.append(key)
            history.append(results[key][1]["text"])
            item = queries[key][1]
            revision = item["seq"]
            if history[-1].strip().upper() == "DONE" and t < starts.get(
                revision + 1, float("inf")
            ):
                reported[revision] = {
                    "seq": revision,
                    "text": item["goal"],
                    "ticket": key,
                    "after": len(history),
                }
            current = None
        elif event == "engine":
            ensure(not engine and p["acks"] == len(frames), "incorrect engine receipts")
            ensure(
                p["jpeg"]
                == sum(1 for _, k, v in data if k == "frame" and not v["repeat"]),
                "wrong number of JPEGs submitted",
            )
            tickets = {
                s["ticket"]: bound.get(k, queries[k][1])["idx"]
                for k, (_, r) in results.items()
                for s in r.get("steps", [])
                if "ticket" in s
            }
            overlap = [
                idx
                for ticket, idx in p["during"]
                if ticket in tickets and frames.get(idx) and tickets[ticket] < idx
            ]
            ensure(
                len(set(overlap)) == len(overlap)
                and all(idx in frames for _, idx in p["during"]),
                "invalid concurrent frames",
            )
            engine = {
                "receipts": p["acks"],
                "jpeg": p["jpeg"],
                "during_generation": len(p["during"]),
                "linked_overlap": len(overlap),
            }
        elif event == "preview":
            encodes = p["encodes"]
            ensure(p["changed"] == len(encodes) + p["superseded"], "encoder accounting")
            ensure(
                p["changed"]
                == sum(1 for _, k, v in data if k == "frame" and not v["repeat"]),
                "changed frames",
            )
            for item in encodes:
                ensure(
                    frames[item["idx"]][0] == item["sha"] and "error" not in item,
                    "stale encode",
                )
            preview = {
                "changed": p["changed"],
                "prepared": len(encodes),
                "coalesced": p["superseded"],
                "fresh_encodes": sum(not r["hit"] for r in encodes),
                "reused": sum(
                    s.get("hits", 0)
                    for _, res in results.values()
                    for s in res.get("steps", [])[:1]
                ),
                "during_decode": sum(
                    any(
                        origin is not None
                        and results[k][1].get("local", 0)
                        > r["end"]
                        >= r["start"]
                        > origin
                        and r["idx"] > queries[k][1]["idx"]
                        for k, origin in origins.items()
                    )
                    for r in encodes
                ),
            }
        elif event == "idle":
            if current is not None:
                ensure(
                    current in results and current not in issued,
                    "pause during a request",
                )
                current = None
            ensure(
                p["seq"] == seq
                and (
                    p["reason"] in ("done", "invalid", "unfinished")
                    or p["reason"] == "scene-cut"
                    and seq in typing_cuts
                ),
                "invalid pause",
            )
            idle_seq = seq
            if "pulse" in p:
                ensure(p["pulse"] is True and "observe" in p, "unexpected pulse")
            if "observe" in p:
                from desktop_scene import Standby

                base = p["observe"]
                ensure(
                    p["reason"] == "done"
                    and history
                    and history[-1].strip().upper() == "DONE"
                    and committed
                    and not offline
                    and armed is None
                    and base == next(reversed(frames)),
                    "not a completed observation",
                )
                sha = frames[base][0]
                armed = Standby(
                    base,
                    sha,
                    (path / (sha + ".jpg")).read_bytes(),
                    pulse=p.get("pulse", False),
                    detail=detail,
                )
        elif event == "wake":
            ensure(
                armed is not None
                and p["seq"] == seq == idle_seq
                and p["new"] == next(reversed(frames))
                and not offline
                and committed,
                "unexpected wake",
            )
            proof = None
            cache = None
            for idx in range(armed.idx + 1, p["new"] + 1):
                ensure(proof is None, "late wake")
                sha, at = frames[idx]
                if not cache or cache[0] != sha:
                    cache = (sha, (path / (sha + ".jpg")).read_bytes())
                proof = armed.observe(idx, sha, cache[1], at)
            ensure(proof and p == dict(proof, seq=seq), "unsupported wake")
            armed = idle_seq = None
            wakes += 1
        elif event not in ("goal", "end"):
            raise ValueError(event)
    ensure(seen == set(frames) and frames, "missing acknowledgements")
    ensure(
        retired == withdrawn
        and set(staged) == retired | released
        and not retired.intersection(released),
        "open preview",
    )
    ensure(set(results) == set(queries) and issued == executed, "open job")
    ensure(
        ack == discarded == cancelled and not cancelled.intersection(executed),
        "cancellation failure",
    )
    times = [x[1] for x in frames.values()]

    def median(x):
        return round(statistics.median(x), 3) if x else None

    return {
        "case": path.name,
        "confirmed": len(confirmed),
        "confirmation_p50": median(confirmed),
        "physical_events": presses,
        "characters_sent": characters,
        "preview": preview,
        "engine": engine,
        "closed": data[-1][2]["reason"],
        "frames": len(frames),
        "local_only": local_frames,
        "stalls": gaps,
        "scene_revisions": visual_updates,
        "wakes": wakes,
        "distinct_jpegs": len(checks),
        "queries": len(queries) - len(primes),
        "drafts": len(primes),
        "staged": len(staged),
        "retired": len(retired),
        "released": len(released),
        "draft_prefill": prepared_drafts,
        "draft_revoked": len(cancelled & primes),
        "draft_actions": len(set(executed) & primes),
        "used_frames": len(
            {
                q["idx"]
                for k, (_, q) in queries.items()
                if k not in bound
                and results[k][1].get("steps")
                or k in bound
                and not bound[k]["prefill"].get("text_prefix")
            }
            | {b["idx"] for k, b in bound.items() if results[k][1].get("steps")}
        ),
        "text_prefills": sum(
            bool(b["prefill"].get("text_prefix")) for b in bound.values()
        ),
        "bound": len(bound),
        "reused_prefills": sum(prefix_hits),
        "finished_bind": len(prefix_hits),
        "tail_after_bind": median(tail),
        "cancelled": len(cancelled),
        "interrupted": len(interrupted),
        "after_cancel": len(set(executed) & cancelled),
        "executed": history,
        "rx_during_decode": sum(
            any(t0 <= t < results[k][0] for k, t0 in first.items())
            for t, e, _ in data
            if e == "seen"
        ),
        "age_action": median(ages),
        "latency": median(latency),
        "max_gap": round(
            max((y - x for x, y in itertools.pairwise(times)), default=0), 3
        ),
        "hz": round((len(times) - 1) / (times[-1] - times[0]), 2)
        if len(times) > 1
        else None,
    }


if __name__ == "__main__":
    for base in sys.argv[1:]:
        for p in sorted(Path(base).glob("*/events.jsonl")):
            print(json.dumps(verify(p.parent), ensure_ascii=False))
