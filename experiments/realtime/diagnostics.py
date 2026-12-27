"""Post-run diagnostics. No functions here are imported by live clients."""

import argparse
import collections
import io
import itertools
import json
import math
from pathlib import Path

from audit import audit, stats
from camera import frame, position
from PIL import Image
from trajectory import Motion


def center(data):
    # Saturated orange foreground against achromatic slate. No labels or
    # metadata needed. The weighted center resists JPEG edge artifacts.
    im = Image.open(io.BytesIO(data)).convert("RGB")
    r, _, b = im.split()
    from PIL import ImageChops

    foreground = ImageChops.subtract(r, b)
    if im.width < 96:
        # A one-pixel edge change exceeds the motion threshold at this
        # scale. Integrate saturation across columns for a subpixel center.
        weights = (
            foreground.point(lambda d: max(0, d - 42))
            .resize((im.width, 1), Image.Resampling.BOX)
            .tobytes()
        )
        mass = sum(weights)
        if not mass:
            raise ValueError("no foreground")
        x = sum((j + 0.5) * v for j, v in enumerate(weights)) / mass
        return x * 160 / im.width - 0.5
    mask = foreground.point(lambda d: 255 if d >= 110 else 0)
    box = mask.getbbox()
    if not box:
        raise ValueError("no foreground")
    return ((box[0] + box[2]) / 2) * 160 / im.width - 0.5


def label(delta):
    if delta > 0:
        return "right"
    if delta < 0:
        return "left"
    return None


def ratio(xs):
    xs = [x for x in xs if x is not None]
    return [sum(xs), len(xs)]


def visibility(times, rows, changes, hz, motion, until):
    """Time-weighted carry-forward diagnostic; never fed back to a model.

    Each issued answer is held until a new answer or a change of question.
    This extra metric is not the correctness at publication.
    """
    events = [(t, 0, i) for i, t in enumerate(times)]
    events.extend((t, 1, None) for t in changes)
    events.extend((r["time"], 2, r["answer"]) for r in rows)
    events.append((until, 3, None))
    last = 0.0
    moving = covered = correct = 0.0
    direct = answer = None
    for t, kind, val in sorted(events):
        if t > until:
            break
        dt = t - last
        if direct is not None:
            moving += dt
            if answer is not None:
                covered += dt
                if direct == answer:
                    correct += dt
        if kind == 0 and val:
            direct = label(position(val, hz, motion) - position(val - 1, hz, motion))
        elif kind == 1:
            answer = None
        elif kind == 2:
            answer = val
        last = t
    return {
        "moving_s": round(moving, 3),
        "answered_s": round(covered, 3),
        "correct_s": round(correct, 3),
    }


def inspect(path, partial=False, pixels=True):
    if not partial:
        base = audit(path)
        if base["mode"] == "replay":
            raise ValueError("not an inference trace")
    else:
        base = {"partial": True}
    times = []
    x = []
    jobs = {}
    current_epoch = 0
    changes = []
    done = {}
    rows = []
    cancel = set()
    seen = set()
    discrepancies = []
    with Path(path).open() as f:
        _, _, hz, seconds, width, count, _, _, ready = json.loads(next(f))
        mode = ready["mode"]
        motion = Motion(hz, hz * seconds, ready.get("scene_seed", 0))
        for line in f:
            if partial and not line.endswith("\n"):
                break
            t, kind, *data = json.loads(line)
            if kind == "frame":
                i = data[0]
                times.append(t)
                expected = position(i, hz, motion)
                a = center(frame(i, hz, width, motion)) if pixels else expected
                if abs(a - expected) > 1:
                    discrepancies.append(i)
                x.append(a)
            elif kind == "change":
                current_epoch = data[0]
                changes.append(t)
            elif kind == "submit":
                seq, ids, epoch = data
                jobs[seq] = [t, ids, epoch]
            elif kind == "cancel":
                cancel.add(data[0])
            elif kind == "rx":
                _at, e = data
                if e["kind"] == "bind":
                    idx = e["idx"]
                    if pixels:
                        tail = center(frame(idx, hz, ready["final_width"], motion))
                        if abs(tail - position(idx, hz, motion)) > 2:
                            discrepancies.append(idx)
                    jobs[e["id"]][1].append(idx)
                if e["kind"] == "done":
                    done[e["id"]] = e
            elif kind == "publish":
                seq, epoch, latest = data
                submitted, ids, original = jobs[seq]
                assert (
                    epoch == current_epoch == original
                    and seq not in cancel
                    and latest == len(times) - 1
                )
                assert len(ids) == count
                seen.update(ids)
                out = done[seq]["text"]
                if mode in ("off", "cache", "ahead"):
                    out = {'"IZQUIERDA"': "left", '"DERECHA"': "right"}.get(out, out)
                end = ids[-1]
                direct = label(
                    position(latest, hz, motion) - position(latest - 1, hz, motion)
                )
                at_capture = label(
                    position(end, hz, motion) - position(end - 1, hz, motion)
                )
                delta = x[latest] - x[latest - 1]
                if pixels and (label(delta) if abs(delta) > 1.5 else None) != direct:
                    discrepancies.append(latest)
                segment = motion.segment(latest)
                stable = segment == motion.segment(ids[0])
                within = motion.segment(end) == motion.segment(ids[0])
                change = motion.segment(latest) != motion.segment(end)
                age = t - times[end]
                row = {
                    "time": t,
                    "seq": seq,
                    "latest": latest,
                    "frame": end,
                    "ids": ids,
                    "answer": out,
                    "epoch": epoch,
                    "age": age,
                    "latency": t - submitted,
                    "direct": direct,
                    "now": direct == out if direct else None,
                    "stable": stable,
                    "consistent": within,
                    "after_turn": change,
                    "segment": segment,
                    "at_capture": at_capture == out if at_capture else None,
                }
                rows.append(row)
    if not partial:
        assert len(times) == hz * seconds
    if not rows:
        raise ValueError("no decisions")
    by_segment = collections.defaultdict(list)
    for row in rows:
        by_segment[row["segment"]].append(row)
    recover = []
    missing = []
    # Only whole turns, starting at the first frame that actually moved.
    for n, start in enumerate(motion.complete_turns(len(times)), 1):
        correct = next(
            (r for r in by_segment[n] if r["now"] and r["latest"] >= start), None
        )
        if correct:
            recover.append(correct["time"] - times[start])
        else:
            missing.append(n)
    windows = []
    for i in range(math.ceil(times[-1] / 600)):
        part = [r for r in rows if i * 600 <= r["time"] < (i + 1) * 600]
        if part:
            windows.append(
                {
                    "start_s": i * 600,
                    "n": len(part),
                    "age": stats([r["age"] for r in part]),
                    "current": ratio(r["now"] for r in part),
                }
            )
    if not partial:
        assert base["current_all"] == ratio(r["now"] for r in rows)
        assert base["published"] == len(rows)
    summary = dict(
        base,
        frames=len(times),
        held=visibility(
            times, rows, changes, hz, motion, times[-1] if partial else seconds
        ),
        published=len(rows),
        unique_published_frames=len(seen),
        current=ratio(r["now"] for r in rows),
        stopped=sum(r["now"] is None for r in rows),
        right=ratio(r["now"] for r in rows if r["direct"] == "right"),
        left=ratio(r["now"] for r in rows if r["direct"] == "left"),
        stable=ratio(r["now"] for r in rows if r["stable"]),
        crossing=ratio(r["now"] for r in rows if not r["stable"]),
        turn_after_capture=ratio(r["now"] for r in rows if r["after_turn"]),
        last_frame=ratio(r["at_capture"] for r in rows),
        literal=dict(collections.Counter(r["answer"] for r in rows)),
        under300=sum(r["age"] < 0.3 for r in rows),
        turn_ms=stats(recover),
        missed_turns=len(missing),
        frame_gap=stats([b - a for a, b in itertools.pairwise(times)]),
        max_gap=round(1000 * max(b - a for a, b in itertools.pairwise(times)), 2),
        pixels_checked=pixels,
        pixel_errors=len(discrepancies),
        windows=windows,
    )
    if discrepancies:
        raise ValueError(discrepancies[:10])
    return summary, rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("trace", nargs="+")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--skip-pixels", action="store_true")
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    for path in args.trace:
        report, records = inspect(path, args.partial, not args.skip_pixels)
        print(path, json.dumps(report))
        if args.save and not args.partial:
            Path(path).with_suffix(".report.json").write_text(
                json.dumps(report, indent=2)
            )
            Path(path).with_suffix(".decisions.json").write_text(json.dumps(records))
