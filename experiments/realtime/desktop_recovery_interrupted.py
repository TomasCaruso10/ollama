"""Keep an interrupted control and the subsequent single desktop separate.

Never resume a desktop after a result or input. This is only the research
harness: the normal actor, input grammar and epoch checks are unchanged.
"""

import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief import GOAL
from desktop_brief_check import request
from desktop_dayview import fingerprint
from desktop_epochs import limits
from desktop_metrics import audit_case
from desktop_recovery import REFERENCE, design
from desktop_recovery_check import grade
from desktop_run import Lab
from desktop_tandem import pair
from desktop_wire import Wire

READY = {
    "event": "ready",
    "backend": "Inkling",
    "mode": REFERENCE,
    "binary": "realtime25",
}


def records(path):
    return [json.loads(x) for x in (path / "events.jsonl").read_text().splitlines()]


def incident(base):
    ensure(
        fingerprint(base / "incident.json")
        == "af743df000230fa5a352d09b40489f44cefe2884f0c4030eb32a1d891474d742",
        "changed incident",
    )
    event = json.loads((base / "incident.json").read_text())
    src = base / event["partial"]
    plan = design(event["series"])
    ensure(
        json.loads((src / "design.json").read_text()) == plan
        and json.loads((src / "backend.json").read_text()) == READY,
        "wrong source",
    )
    for side, sha in event["original"].items():
        ensure(
            fingerprint(src / ("brief" + side) / "events.jsonl") == sha,
            "old source changed",
        )
    first, last = plan["order"]
    ensure(set(event["original"]) == {first, last}, "incomplete record")
    completed = records(src / ("brief" + first))
    ensure(limits(completed)["first"] == [0, 0], "wrong first epoch")
    request(completed)
    incomplete = records(src / ("brief" + last))
    request(incomplete)
    ensure(
        incomplete[0][2]["cleared"] == limits(completed)["last"]
        and not any(
            k in ("end", "result", "execute", "executed", "interrupted")
            for t, k, v in incomplete
        )
        and sum(k == "ask" for t, k, v in incomplete) == 1,
        "not a pre-response interruption",
    )
    return event, plan


def run(folder, host, peer, series, mode):
    root = Path(folder)
    event, plan = incident(root.parent)
    ensure(
        root.name == event["separate"]
        and series == plan["series"]
        and mode == REFERENCE,
        "not the interrupted control",
    )
    root.mkdir(mode=0o700)
    (root / "design.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    side = plan["order"][1]
    with socket.socket() as sock:
        sock.bind((host, 0))
        sock.listen(1)
        sock.settimeout(120)
        print(sock.getsockname()[1], flush=True)
        conn, addr = sock.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected node")
            lab = Lab(
                Wire(conn), root, plan["width"], plan["budget"], source=pair, watch=True
            )
            ready = lab.get("ready")
            ensure(ready == READY, "other mode")
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.feed = lab.native_revision = True
            lab.follow = lab.reflect = lab.orient = lab.reread = False
            lab.timeout = 540
            lab.trial(
                "brief" + side,
                "counter",
                plan["files"],
                GOAL,
                reference=plan["fixtures"][side],
                announce_focus=True,
            )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "receiver not closed")


def lost(base):
    # This partial record already contains delivered gestures: ineligible to restart.
    file = base / "lost.json"
    ensure(
        fingerprint(file)
        == "87c32de818f9af552bd507463db9f3e4e1aef3d10350ec4118b60f39ef3aa63f",
        "changed omission",
    )
    event = json.loads(file.read_text())
    root = base / event["partial"]
    plan = design(event["series"])
    ensure(
        json.loads((root / "design.json").read_text()) == plan
        and json.loads((root / "backend.json").read_text()) == READY,
        "wrong incomplete pair",
    )
    first, last = plan["order"]
    for side in (first, last):
        ensure(
            fingerprint(root / ("brief" + side) / "events.jsonl")
            == event["original"][side],
            "different omission source",
        )
    done = records(root / ("brief" + first))
    rest = records(root / ("brief" + last))
    request(done)
    request(rest)
    ensure(
        limits(done)["last"] == rest[0][2]["cleared"]
        and not any(k == "end" for _, k, v in rest)
        and sum(k == "executed" for _, k, v in rest) == event["executed"]
        and event["executed"] > 0,
        "not an interrupted active trial",
    )
    return event, plan


def separate(base, readings=None, *, closed_only=False):
    event, plan = (lost if closed_only else incident)(base)
    first, last = plan["order"]
    paths = {first: base / event["partial"] / ("brief" + first)}
    if not closed_only:
        paths[last] = base / event["separate"] / ("brief" + last)
        ensure(
            json.loads((paths[last].parent / "backend.json").read_text()) == READY
            and json.loads((paths[last].parent / "design.json").read_text()) == plan,
            "different run",
        )
    sources = {
        side: {
            k: fingerprint(path / k)
            for k in ("events.jsonl", "initial-view.png", "final-view.png")
        }
        for side, path in paths.items()
    }
    marks = base / (
        "retained.readings.json" if closed_only else "separate.readings.json"
    )
    if readings is None:
        recorded = json.loads(marks.read_text())
        ensure(sources == recorded["sources"], "different reads")
        readings = recorded["readings"]
    else:
        ensure(not marks.exists(), "already scored")
    ensure(set(readings) == set(paths), "missing side")
    items = {}
    for side, path in paths.items():
        events = records(path)
        ensure(limits(events)["first"] == [0, 0], "not separate epochs")
        stats = audit_case(path)
        ensure(stats["totals"]["after_cancel"] == 0, "input after cancellation")
        facts = grade(path / "home", plan["series"], side, readings[side])
        issued = {p["id"] for _, k, p in events if k == "executed"}
        retired = {p["id"] for _, k, p in events if k == "revision"}
        out = [p for _, k, p in events if k == "result"]
        results = [
            p
            for p in out
            if p["reason"] in ("stop", "length") and p["id"] not in retired
        ]
        ensure(0 < len(results) <= plan["budget"], "wrong count")
        items[side] = dict(
            facts,
            all=all(facts.values()),
            first=request(events),
            reading=readings[side],
            closed=stats["closed"],
            seconds=stats["active_s"],
            hash=stats["hash"],
            actions=[p["text"] for p in out if p["id"] in issued],
            decisions=len(results),
            frames=stats["totals"]["sent"],
            length=sum(p["reason"] == "length" for p in results),
        )
    if not marks.exists():
        with marks.open("x") as f:
            json.dump({"readings": readings, "sources": sources}, f, indent=2)
    return {"series": plan["series"], "mode": REFERENCE, "items": items}, {
        s: p.parent.name for s, p in paths.items()
    }


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(*sys.argv[2:])
    elif sys.argv[1] == "score":
        print(
            separate(Path(sys.argv[2]), {"left": sys.argv[3], "right": sys.argv[4]})[0]
        )
