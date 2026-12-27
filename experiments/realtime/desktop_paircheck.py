"""Offline two-window audit; never called by the screen or runner."""

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

from desktop_audit import ensure, verify
from desktop_cases import PAIR_FAMILIES, PAIRS
from desktop_review import final_state


def evidence(root, name):
    dest = root / name
    counts = verify(dest)
    rows = [
        json.loads(line) for line in (dest / "events.jsonl").read_text().splitlines()
    ]
    program, _, task, _, ref = PAIRS[name]
    asks = [p for t, k, p in rows if k == "ask"]
    ensure(asks and all(q["goal"] == task for q in asks), "wrong goal")
    ensure(
        not asks[0]["past"] and not asks[0].get("partial"), "transferred another task"
    )
    ensure(all(s not in task for s in ref.splitlines()), "answer present in prompt")
    ensure([p["text"] for t, k, p in rows if k == "input"] == [task], "input mismatch")
    image = dest / (
        next(
            p["sha"] for t, k, p in rows if k == "frame" and p["idx"] == asks[0]["idx"]
        )
        + ".jpg"
    )
    f = dest / "home" / "Referencia.txt"
    ensure(
        not f.is_symlink() and f.is_file() and f.stat().st_size <= 128, "bad reference"
    )
    with Image.open(image) as src:
        pixels = src.convert("RGB")
    return {
        "room": name,
        "program": program,
        "goal": task,
        "reference": ref.strip(),
        "initial": image.stem,
        "initial_ask": asks[0]["idx"],
        "unchanged": f.read_bytes() == ref.encode(),
        "file": final_state(dest),
        "results": [p.get("text") for _, k, p in rows if k == "result"],
        "final": hashlib.sha256((dest / "final.png").read_bytes()).hexdigest(),
        "closed": counts["closed"],
        "entries": counts["physical_events"],
        "sent": counts["frames"],
        "after": counts["after_cancel"],
    }, pixels


def compare(root, plan):
    plans = json.loads(plan.read_text())
    ensure(json.loads(json.dumps(PAIRS)) == plans["cases"], "fixture drift")
    answers = []
    for family in PAIR_FAMILIES:
        (a, one), (b, two) = [evidence(root, family + x) for x in "ab"]
        ensure(
            a["reference"] != b["reference"]
            and a["goal"] == b["goal"]
            and a["program"] == b["program"],
            "not a control",
        )
        ensure(PAIRS[a["room"]][1] == PAIRS[b["room"]][1], "different files")
        ensure(one.size == two.size, "resolution mismatch")
        # The measured image is the actual first JPEG for the model, not
        # the earlier lossless setup PNG. Small blink changes are reported.
        diff = ImageChops.difference(one, two)

        def nchg(box, diff=diff):
            changed = diff.crop(box)
            r, g, b = changed.split()
            return (
                changed.width * changed.height
                - ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()[0]
            )

        x = round(206 * one.width / 800)
        left = nchg((0, 0, x, one.height))
        right = nchg((x, 0, one.width, one.height))
        ensure(left > 0, "same reference pixels")
        answers.append(
            {
                "family": family,
                "left_delta": left,
                "right_delta": right,
                "results": [a, b],
            }
        )
    return {
        "plan": hashlib.sha256(plan.read_bytes()).hexdigest(),
        "backend": json.loads((root / "backend.json").read_text()),
        "pairs": answers,
    }


def main(path, source):
    path = Path(path)
    report = compare(path, Path(source))
    Path(str(path) + ".paired.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )
    for row in report["pairs"]:
        print(
            row["family"],
            "delta",
            row["left_delta"],
            row["right_delta"],
            [(r["unchanged"], r["file"], r["closed"]) for r in row["results"]],
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
