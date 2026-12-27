"""Keep pre-observation setup failures separate from both real desktops.

Only for the offline harness. Never import scoring or expected results in the
single-desktop launch path. Neither the client nor any actions are modified.
"""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import contiguous, inspect, limits
from desktop_recovery_second import design, documents, lab
from desktop_recovery_transfer import READY


def load(path):
    return json.loads(path.read_text())


def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)


def bare(path):
    ensure(path.is_dir() and not path.is_symlink(), "missing setup record")
    ensure(
        {e.name for e in path.iterdir()} == {"guest.log", "home"}
        and (path / "home").is_dir(),
        "not a pre-observation failure",
    )
    ensure(not any(e.is_symlink() for e in path.rglob("*")), "unexpected link")
    return {
        str(e.relative_to(path)): fingerprint(e) for e in path.rglob("*") if e.is_file()
    }


def epoch(path):
    events = [json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()]
    info = limits(events)
    contiguous([info])
    return {
        "events": fingerprint(path / "events.jsonl"),
        "frames": info["frames"],
        "last": info["last"],
    }


def boot(root):
    plan = load(root / "design.json")
    ensure(
        plan == design()[plan["index"] - 1] and load(root / "backend.json") == READY,
        "different fixtures",
    )
    done, missing = [e[0] for e in plan["tasks"]]
    return plan, done, missing


def incident(root):
    plan, done, missing = boot(root)
    file = root.with_suffix(".startup.json")
    rec = load(file)
    ensure(
        rec["tag"] == root.name
        and rec["first"] == epoch(root / done)
        and rec["design"] == fingerprint(root / "design.json"),
        "first desktop changed",
    )
    ensure(
        rec["untouched"] == bare(root.with_suffix(".startup") / missing),
        "unexpected setup output",
    )
    ensure(
        rec["original_receipt"] == "start-" + root.name + " " + rec["source"]
        and rec["rechecked"] == rec["source"],
        "client mismatch",
    )
    return rec, plan, done, missing


def preserve(root, source, receipt, rechecked, diagnosis):
    _spec, done, missing = boot(root)
    ensure(
        inspect(root)["resets"] == 1
        and source == rechecked
        and receipt == "start-" + root.name + " " + source,
        "wrong segment",
    )
    ensure(not root.with_suffix(".client.json").exists(), "already closed")
    folder = root.with_suffix(".startup")
    record = {
        "tag": root.name,
        "source": source,
        "first": epoch(root / done),
        "design": fingerprint(root / "design.json"),
        "untouched": bare(root / missing),
        "original_receipt": receipt,
        "rechecked": rechecked,
        "reason": diagnosis,
    }
    ensure(not root.with_suffix(".startup.json").exists(), "existing startup incident")
    folder.mkdir(mode=0o700)
    (root / missing).rename(folder / missing)
    save(root.with_suffix(".startup.json"), record)
    incident(root)


def run(folder, host, peer, number, mode):
    part = Path(folder)
    root = part.with_name(part.name.removesuffix("Part"))
    ensure(root != part and not part.exists(), "use a new segment")
    _, spec, _, missing = incident(root)
    ensure(
        not (root / missing).exists()
        and inspect(root)["resets"] == 1
        and spec["index"] == int(number),
        "not an unstarted desktop",
    )
    with documents():
        original = lab.PAIRS
        try:
            single = list(original)
            single[int(number) - 1] = (missing,)
            lab.PAIRS = tuple(single)
            ensure(
                lab.plan(int(number)) == dict(spec, tasks=spec["tasks"][1:]),
                "changed task",
            )
            lab.run(folder, host, peer, number, mode)
        finally:
            lab.PAIRS = original


def split_receipts(root, marker):
    rec, spec, done, missing = incident(root)
    side = root.with_name(root.name + "Part")
    first, other = epoch(root / done), epoch(root / missing)
    ensure(
        {p.parent.name for p in root.glob("*/events.jsonl")} == {done, missing},
        "wrong desktops",
    )
    ensure(
        load(side / "design.json") == dict(spec, tasks=spec["tasks"][1:])
        and load(side / "backend.json") == READY,
        "new session changed",
    )
    client = load(side.with_suffix(".client.json"))
    ensure(
        rec["source"] == marker["source"] and client == dict(marker, tag=side.name),
        "split clients differ",
    )
    parts = {
        "first": first,
        "second": other,
        "boot": fingerprint(root.with_suffix(".startup.json")),
        "part": fingerprint(side.with_suffix(".client.json")),
    }
    return parts


def assemble(root):
    rec, spec, _, missing = incident(root)
    side = root.with_name(root.name + "Part")
    marker = load(side.with_suffix(".client.json"))
    ensure(
        marker["source"] == rec["source"] and marker["tag"] == side.name,
        "mismatched client",
    )
    ensure(
        not (root / missing).exists()
        and inspect(side)["resets"] == 1
        and inspect(root)["resets"] == 1,
        "expected two independent sessions",
    )
    ensure(
        load(side / "design.json") == dict(spec, tasks=spec["tasks"][1:])
        and load(side / "backend.json") == READY,
        "different single task",
    )
    epoch(side / missing)
    ensure(not root.with_suffix(".client.json").exists(), "already assembled")
    (side / missing).rename(root / missing)
    marker["tag"] = root.name
    parts = split_receipts(root, marker)
    save(root.with_suffix(".client.json"), dict(marker, segments=parts))
    return parts


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit("run NEW_SEGMENT HOST PEER PAIR MODE")
