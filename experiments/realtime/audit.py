"""Offline only. Establish truth using actual emitted frame indices."""

import hashlib
import json
import math
import statistics
import sys

from camera import frame, position
from trajectory import Motion


def stats(xs):
    if not xs:
        return None
    xs = sorted(x * 1000 for x in xs)
    return [
        round(statistics.median(xs), 2),
        round(xs[math.ceil(0.95 * len(xs)) - 1], 2),
    ]


def audit(path):
    times = []
    hashes = []
    jobs = {}
    valid = {}
    cancelled = set()
    terminal = {}
    cancel_ack = set()
    prepared = {}
    skipped = set()
    acks = []
    backlog = []
    chosen = set()
    bound = {}
    first = {}
    pending = None
    epoch = 0
    finished = False
    assert __debug__, "requires assertions"
    with open(path) as f:
        _, kind, hz, seconds, width, count, step, change, ready = json.loads(next(f))
        assert kind == "start"
        split = ready["mode"].startswith("split")
        total = hz * seconds
        motion = Motion(hz, total, ready.get("scene_seed", 0))
        lookback = ready.get("lookback", 0)
        assert 0 <= lookback < 32
        assert not lookback or (split and ready["mode"].endswith("_fresh"))
        for line in f:
            t, kind, *args = json.loads(line)
            if kind == "frame":
                i, digest = args
                assert i == len(times)
                assert hashlib.sha256(frame(i, hz, width, motion)).hexdigest() == digest
                times.append(t)
                hashes.append(digest)
            elif kind == "backlog":
                assert args[0] == len(times) - 1
                backlog.append(args[1])
            elif kind == "submit":
                seq, ids, gen = args
                assert seq == len(jobs) + 1 and gen == epoch and pending is None
                assert ids == [
                    len(times) - 1 - lookback - i * step
                    for i in reversed(range(count - 1 if split else count))
                ]
                assert ids[0] >= 0
                jobs[seq] = (t, ids, gen)
                pending = seq
                chosen.update(ids)
            elif kind == "change":
                epoch += 1
                assert args == [epoch] and len(times) - 1 == epoch * change
            elif kind == "cancel":
                assert args == [pending] and pending is not None
                cancelled.add(pending)
                pending = None
            elif kind == "rx":
                at, e = args
                k = e["kind"]
                seq = e.get("id")
                if seq is not None:
                    assert seq in jobs
                if k == "frame":
                    idx = e["idx"]
                    assert (
                        idx == len(acks)
                        and hashes[idx] == e["sha"]
                        and at >= times[idx]
                    )
                    acks.append(at - times[idx])
                elif k == "bind":
                    idx = e["idx"]
                    assert (
                        split
                        and seq not in bound
                        and jobs[seq][1][-1] < idx < len(times)
                    )
                    assert (
                        e["sha"]
                        == hashlib.sha256(
                            frame(idx, hz, ready["final_width"], motion)
                        ).hexdigest()
                    )
                    if ready["mode"].endswith("_fresh"):
                        assert idx > e["floor"] >= jobs[seq][1][-1] + lookback
                    assert "text" not in e["prefix"] and "token" not in e["prefix"]
                    bound[seq] = e
                    chosen.add(idx)
                elif k == "prepared":
                    idx = e["idx"]
                    assert idx not in prepared and e["cached"]
                    prepared[idx] = (at, e)
                elif k == "skipped":
                    assert e["idx"] not in skipped
                    skipped.add(e["idx"])
                elif k == "first":
                    assert seq not in first
                    first[seq] = at
                elif k in ("done", "closed"):
                    assert seq not in terminal
                    terminal[seq] = (at, e)
                elif k == "cancel_ack":
                    assert seq in cancelled and seq not in cancel_ack
                    cancel_ack.add(seq)
                elif k == "finished":
                    finished = True
                else:
                    raise ValueError(e)
            elif kind == "publish":
                seq, gen, latest = args
                assert seq == pending and gen == epoch == jobs[seq][2]
                assert seq not in cancelled and seq not in valid
                assert latest == len(times) - 1 and terminal[seq][1]["kind"] == "done"
                assert terminal[seq][0] <= t
                valid[seq] = (t, latest)
                pending = None
            elif kind == "end":
                assert finished and args == [total, len(jobs)]
                break
            else:
                raise ValueError(kind)
        else:
            raise ValueError("no end")
        assert not f.read()
    assert (
        len(acks) == len(times) == total
        and set(jobs) == set(terminal) == set(valid) | cancelled
    )
    assert cancelled == cancel_ack and pending is None
    if ready["mode"] in ("ahead", "next_ahead"):
        assert set(prepared).isdisjoint(skipped) and set(prepared) | skipped == set(
            range(total)
        )
    rows = []
    for seq, (published, latest) in valid.items():
        start, ids, _ = jobs[seq]
        _, e = terminal[seq]
        try:
            answer = json.loads(e["text"])
        except ValueError:
            answer = None

        if split:
            ids = ids + [bound[seq]["idx"]]
        single = split or ready["mode"] in ("next", "normal", "next_ahead")
        if single:
            answer = e["text"]

        def direction(i, j, single=single):
            delta = position(j, hz, motion) - position(i, hz, motion)
            if single:
                return ("right" if delta > 0 else "left") if delta else None
            return ("DERECHA" if delta > 0 else "IZQUIERDA") if delta else None

        observed = direction(ids[0], ids[-1])
        current = direction(latest - 1, latest)
        stable = motion.segment(ids[0]) == motion.segment(ids[-1])
        rows.append(
            {
                "age": published - times[ids[-1]],
                "lat": published - start,
                "queue": start - times[ids[-2] if split else ids[-1]],
                "span": times[ids[-1]] - times[ids[0]],
                "oldest": published - times[ids[0]],
                "ok": observed == answer if stable and observed else None,
                "now": current == answer if current else None,
                "prefill": e["eval_us"] / 1e6
                if single
                else e["prompt_eval_duration"] / 1e9,
                "decode": e.get("decode_us", 0) / 1e6
                if single
                else e["eval_duration"] / 1e9,
            }
        )
    # Wall clock on the source; never subtract clocks on different hosts.
    # The residual includes CPU, both network legs and scheduling, not
    # a direct measurement of either network direction.
    stages = {}
    if split:
        for label, items in [
            ("prefix", [bound[i]["prefix"] for i in valid]),
            ("last", [terminal[i][1] for i in valid]),
        ]:
            stages[label] = {
                name: stats([item[name] / 1e6 for item in items if name in item])
                for name in ("prepare_us", "queue_us", "eval_us")
            }
        stages["residual"] = stats(
            [
                t
                - times[bound[i]["idx"]]
                - sum(
                    terminal[i][1].get(key, 0) / 1e6
                    for key in ("prepare_us", "queue_us", "eval_us")
                )
                for i, (t, _) in valid.items()
            ]
        )
    both = [r for r in rows if None not in (r["ok"], r["now"])]
    return dict(
        mode=ready["mode"],
        wording=ready.get("wording", "base"),
        count=count,
        source_width=width,
        seed=ready.get("scene_seed", 0),
        lookback=lookback,
        hz=hz,
        seconds=seconds,
        frames=total,
        stages=stages,
        bound=len(bound),
        cancelled_after_bind=sum(i in cancelled for i in bound),
        stale_published=len(cancelled.intersection(valid)),
        dispatch_lag=stats([t - i / hz for i, t in enumerate(times)]),
        sha=hashlib.sha256("".join(hashes).encode()).hexdigest()[:16],
        backlog_frames=len(backlog),
        peak_backlog=max(backlog, default=0),
        selected=len(chosen),
        prepared=len(prepared),
        skipped=len(skipped),
        jobs=len(jobs),
        cancelled=len(cancelled),
        late=sum(terminal[i][1]["kind"] == "done" for i in cancelled),
        published=len(valid),
        full_prefix=sum(
            terminal[i][1]["cached"] >= bound[i]["prefix"]["tokens"] for i in valid
        )
        if split
        else None,
        wait=stats(
            [bound[k]["wait"] for k in valid if k in bound and "wait" in bound[k]]
        ),
        oldest=stats([r["oldest"] for r in rows]),
        span=stats([r["span"] for r in rows]),
        current_all=[
            sum(r["now"] is True for r in rows),
            sum(r["now"] is not None for r in rows),
        ],
        comparable=len(both),
        ok=sum(r["ok"] for r in both),
        now=sum(r["now"] for r in both),
        lost=sum(r["ok"] and not r["now"] for r in both),
        ack=stats(acks),
        early=sum(
            at < jobs[k][0]
            for k in valid
            for i in jobs[k][1]
            if i in prepared
            for at, _ in [prepared[i]]
        ),
        prep_wait=stats([e["queue_us"] / 1e6 for _, e in prepared.values()]),
        prep_work=stats([e["worker_us"] / 1e6 for _, e in prepared.values()]),
        **{
            key: stats([r[key] for r in rows])
            for key in ("age", "lat", "queue", "prefill", "decode")
        },
    )


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(path, json.dumps(audit(path)))
