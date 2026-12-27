"""Offline only. Neither file paths nor expected data are shown to the model."""

import hashlib
import json
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_tandem import CASES

EXPECTED = {
    "boxa": "rio64.txt",
    "boxb": "luz28.txt",
    "adda": "103",
    "addb": "69",
    "formsa": "112",
    "formsb": "95",
}
for group, number in {
    "ticket": "101",
    "bill": "57",
    "cart": "75",
    "carton": "63",
    "slate": "86",
    "frost": "67",
    "surf": "79",
    "clay": "31",
    "birch": "83",
    "spruce": "72",
    "ash": "68",
    "cedar": "42",
}.items():
    for side in ("left", "right"):
        EXPECTED[group + side] = number


def matches(folder, expected):
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or {p.name for p in folder.iterdir()} != set(expected)
    ):
        return False
    return all(
        matches(folder / name, val)
        if isinstance(val, dict)
        else content(folder / name) == val.encode()
        for name, val in expected.items()
    )


def content(path):
    path = Path(path)
    if (
        path.is_symlink()
        or path.parent.is_symlink()
        or not path.is_file()
        or path.stat().st_size > 4096
    ):
        return None
    return path.read_bytes()


def check(root):
    root = Path(root)
    plans = json.loads((root / "cases.json").read_text())
    summary = []
    for name, plan in plans.items():
        kind, index, goal, reference = CASES[name]
        ensure([kind, index, goal, reference] == plan, "unrecognized input")
        desired = EXPECTED[name]
        ensure(desired not in goal and desired not in reference, "answer in input")
        p = root / name
        info = verify(p)
        home = p / "home"
        ensure(
            home.is_dir()
            and not home.is_symlink()
            and not (home / "work").is_symlink(),
            "incorrect fixture",
        )
        note = content(home / "Referencia.txt")
        valid = note in (desired.encode(), (desired + "\n").encode())
        intact = None
        if kind == "counter":
            intact = matches(home / "work", index)
        if kind == "files":
            source = home / "work" / "Caja"
            intact = (
                not source.is_symlink()
                and source.is_dir()
                and {p.name for p in (home / "work").iterdir()} == {"Caja"}
                and {p.name for p in source.iterdir()} == set(index["Caja"])
                and content(source / desired) == index["Caja"][desired].encode()
            )
        events = [
            json.loads(line) for line in (p / "events.jsonl").read_text().splitlines()
        ]
        ensure(
            [m["text"] for t, e, m in events if e == "input"] == [goal],
            "unexpected intervention",
        )
        asks = [(t, m) for t, e, m in events if e == "ask"]
        ensure(asks and all(m["goal"] == goal for _, m in asks), "goal mismatch")
        frames = {m["idx"]: m for t, e, m in events if e == "frame"}
        commands = [(t, m) for t, e, m in events if e == "execute"]
        reveal = next(
            (t for t, m in commands if m["op"] not in ("WAIT", "MOVE", "DONE")), None
        )
        original = [
            frames[m["idx"]]["sha"] for t, m in asks if reveal is None or t <= reveal
        ]
        exposures = [
            {"frame": m["idx"], "sha": frames[m["idx"]]["sha"]}
            for t, m in asks
            if reveal is not None and t > reveal
        ]
        summary.append(
            {
                "case": name,
                "before": original,
                "prompt_sha": hashlib.sha256(goal.encode()).hexdigest(),
                "seen_after": exposures,
                "saved": valid,
                "files_intact": intact,
                "task_result_needs_review": "screen and steps",
                "queries": info["queries"],
                "actions": info["executed"],
                "frames": info["frames"],
                "stale": info["after_cancel"],
                "end": info["closed"],
            }
        )
    boxes = [p for p in summary if p["case"].startswith("box")]
    matched = (
        len(boxes) > 1
        and len({q["prompt_sha"] for q in boxes}) == 1
        and len({tuple(q["before"]) for q in boxes}) == 1
    )
    data = {"identical_box_start": matched, "tasks": summary}
    Path(str(root) + ".tandem.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False)
    )
    print(
        matched,
        [
            (m["case"], m["saved"], m["files_intact"], m["end"], m["stale"])
            for m in summary
        ],
    )
    return data


if __name__ == "__main__":
    check(sys.argv[1])
