"""Post-run only: distinguish a publication gap from an old observation."""

import json
import sys

from audit import audit, stats


def summarize(events):
    """Use source times and worker *durations* only. Input already audited."""
    frames = {}
    submitted = {}
    bound = {}
    done = {}
    previous = longest = None
    count = 0
    slow = []
    for t, kind, *args in events:
        if kind == "frame":
            frames[args[0]] = t
        elif kind == "submit":
            submitted[args[0]] = t
        elif kind == "rx":
            at, event = args
            if event["kind"] == "bind":
                bound[event["id"]] = (event["idx"], at)
            elif event["kind"] == "done":
                done[event["id"]] = event
        elif kind == "publish":
            seq = args[0]
            count += 1
            tail, received = bound[seq]
            sample = done[seq]
            started = submitted[seq]
            assert started <= frames[tail] <= received <= t
            age = t - frames[tail]
            queued = sample["queue_us"] / 1e6
            evaluated = sample["eval_us"] / 1e6
            elapsed = sample["elapsed"]
            assert 0 <= queued and 0 <= evaluated and queued + evaluated <= elapsed
            if age > 1:
                slow.append((queued, evaluated, received - frames[tail]))
            if previous is not None:
                gap = t - previous
                assert previous <= started
                if longest is None or gap > longest["gap_s"]:
                    # before_submit can include canceled work. Outside the
                    # worker includes both network legs, queues and local CPU.
                    longest = {
                        "id": seq,
                        "gap_s": gap,
                        "before_submit_s": started - previous,
                        "worker_s": elapsed,
                        "outside_worker_s": t - started - elapsed,
                        "age_s": age,
                    }
            previous = t
    if longest:
        longest = {k: round(v, 6) for k, v in longest.items()}
    return {
        "published": count,
        "age_over_1s": len(slow),
        "over_1s_queue_gt_500ms": sum(q > 0.5 for q, _, _ in slow),
        "over_1s_eval_gt_500ms": sum(e > 0.5 for _, e, _ in slow),
        "over_1s_capture_to_bind_gt_500ms": sum(b > 0.5 for _, _, b in slow),
        "over_1s_queue_ms": stats([q for q, _, _ in slow]),
        "over_1s_eval_ms": stats([e for _, e, _ in slow]),
        "longest": longest,
    }


def check(path):
    base = audit(path)
    if not base["mode"].startswith("split") or not base["mode"].endswith("_fresh"):
        raise ValueError("requires a fresh split trace")
    with open(path) as stream:
        result = summarize(map(json.loads, stream))
    assert result["published"] == base["published"]
    return result


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(file, json.dumps(check(file)))
