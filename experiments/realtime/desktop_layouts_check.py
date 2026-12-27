"""Offline checker. Saved output, side effects and motion, not model claims."""

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

from desktop_audit import ensure, verify
from desktop_epochs import inspect
from desktop_layouts import encode, layout
from desktop_scene import delta
from desktop_tandem_check import content

LABELS = {
    "pilot": {"invoice": "123", "drawer": "brisa32.txt", "ledger": "87"},
    "held": {"invoice": "29", "drawer": "norte71.txt", "ledger": "161"},
}
LOCKED = {
    "pilot": "671407a92eec4415473f00f2f7c62eb0feda7985b702dfa51ee91bea988b42aa",
    "held": "31ac49e28124b34d9dfa082f9a3fedfe873e7470eb0aa44edfd6aa7975912a67",
}


def signature(plan):
    raw = encode(plan)
    ensure(hashlib.sha256(raw).hexdigest() == LOCKED[plan["suite"]], "design changed")


def goal_check(rows, task):
    asks = [m for _, k, m in rows if k == "ask"]
    ensure(
        asks and not asks[0]["past"] and not asks[0].get("partial"), "inherited state"
    )
    ensure(
        [m["text"] for _, k, m in rows if k == "input"] == [task], "extra intervention"
    )
    ensure(all(m["goal"] == task for m in asks), "user request was rewritten")


def zones(side):
    left = side == "left"
    return (
        ((0, 0, 594, 600), (594, 0, 800, 600))
        if left
        else ((206, 0, 800, 600), (0, 0, 206, 600))
    )


def match(a, b):
    def parts(base, side):
        with Image.open(base / "initial-view.png") as pic:
            ensure(pic.size == (800, 600), "wrong size")
            return [pic.convert("RGB").crop(zone) for zone in zones(side)]

    x = parts(a, "left")
    y = parts(b, "right")
    return dict(
        zip(
            ("foreground", "note"),
            (delta(p, q) for p, q in zip(x, y, strict=True)),
            strict=True,
        )
    )


def outcome(root, case, expected):
    source = root / case["tag"]
    goal = case["goal"]
    ensure(
        expected not in goal and expected not in case["reference"],
        "solution in request",
    )
    info = verify(source)
    rows = [json.loads(s) for s in (source / "events.jsonl").read_text().splitlines()]
    goal_check(rows, goal)
    home = source / "home"
    work = home / "work"
    ensure(
        home.is_dir()
        and not home.is_symlink()
        and not work.is_symlink()
        and work.is_dir(),
        "unsafe home",
    )
    note = content(home / "Referencia.txt")
    files = case["files"]
    intact = set(files) == {p.name for p in work.iterdir()}
    if files:
        folder = work / "Caja"
        intact = (
            intact
            and not folder.is_symlink()
            and folder.is_dir()
            and {p.name for p in folder.iterdir()} == {expected}
            and content(folder / expected) == b"documento de prueba\n"
        )
    saved = note in (expected.encode(), (expected + "\n").encode())
    input_seen = [
        m["args"][0] for _, k, m in rows if k == "execute" and m["op"] == "TYPE"
    ]
    coords = [
        m["args"][0]
        for _, k, m in rows
        if k == "execute" and m["op"] in ("CLICK", "MOVE", "DOUBLE", "RIGHT")
    ]
    a, b = zones(case["app_side"])
    return {
        "stored": saved,
        "work_unchanged": intact,
        "claims": info["closed"],
        "frames": info["frames"],
        "queries": info["queries"],
        "stale": info["after_cancel"],
        "literal_entered": expected in input_seen,
        "pointed_app": any(a[0] <= x < a[2] for x in coords),
        "pointed_editor": any(b[0] <= x < b[2] for x in coords),
        "end_view": hashlib.sha256(
            (source / "final-view.png").read_bytes()
        ).hexdigest(),
        "review": "Inspect the final application pixels and steps separately. A saved number alone is not full task success.",
    }


def score(root):
    root = Path(root)
    design = json.loads((root / "design.json").read_text())
    suite = design["suite"]
    signature(design)
    ensure(layout(suite) == design, "plan changed")
    pairs = {}
    checked = {}
    for case in design["tasks"]:
        family = case["family"]
        name = case["tag"]
        result = outcome(root, case, LABELS[suite][family])
        print(name, result["stored"], result["work_unchanged"], result["claims"])
        checked[name] = result
        pairs.setdefault(family, {})[case["app_side"]] = root / name
    differences = {k: match(p["left"], p["right"]) for k, p in pairs.items()}
    data = {"areas": differences, "files": checked, "session": inspect(root)}
    Path(str(root) + ".layouts.json").write_text(json.dumps(data, indent=2))
    print("differences", differences, "session", data["session"])


if __name__ == "__main__":
    score(sys.argv[1])
