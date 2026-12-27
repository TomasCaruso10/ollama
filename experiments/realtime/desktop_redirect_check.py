"""Two redirects in one episode: verify the physical prefix and the final state.

Post-run only. A manual label is tied to all three screen instants.
"""

import json
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_dayview import fingerprint
from desktop_deskday import design, seal
from desktop_deskday_check import trace
from desktop_epochs import inspect
from desktop_recall import content

SCHEDULE = {
    "A": (
        "puerto",
        ["left", "right"],
        "a3804f576e35117b4f5f3d26f156a843e43105345ca4f2154a84500133835d1c",
        "82",
        "costa.txt",
    ),
    "B": (
        "valle",
        ["right", "left"],
        "89ae8a650705e4b6047dcf89f87df85743482325b98a36258f250e2ae573570f",
        "57",
        "mesa.txt",
    ),
}
MODE = "device-journal2-anchor-minimal"


def read(path):
    return json.loads(path.read_text())


def screens(item, data, steps):
    split = next(p["received"] for _, k, p in data if k == "input" and p["seq"] == 5)
    first = next(
        p
        for _, k, p in data
        if k in ("frame", "local_frame") and p["captured"] >= split + 0.25
    )
    files = [
        item / (first["sha"] + ".jpg"),
        item / (steps[2]["checkpoint"][1] + ".jpg"),
        item / "final-view.png",
    ]
    ensure(all(fingerprint(p) == p.stem for p in files[:2]), "screen changed")
    return [f.name for f in files], [fingerprint(f) for f in files]


def consumed(root, name):
    folder = root / "home" / "work"
    ensure(
        folder.is_dir() and not folder.is_symlink() and not folder.parent.is_symlink(),
        "invalid folder",
    )
    files = list(folder.iterdir())
    return (
        len(files) == 1
        and files[0].name == name
        and not files[0].is_symlink()
        and content(files[0]) == b"Archivo de prueba\n"
    )


def receipts(rows):
    tickets = {p["id"]: p for _, k, p in rows if k == "ask"}
    acts = {p["id"]: p for _, k, p in rows if k == "execute"}
    cutoff = {p["seq"]: p["received"] for _, k, p in rows if k == "input"}
    partial = [
        (t, p)
        for t, k, p in rows
        if k == "interrupted" and p["seq"] == 4 and acts[p["id"]]["op"] == "TYPE"
    ]
    revoked = {p["id"] for _, k, p in rows if k == "revision" and p["reason"] == "text"}
    second = {key for key, q in tickets.items() if q["seq"] == 8}
    first = {
        p["id"]
        for t, k, p in rows
        if k == "first" and p["id"] in second and t <= cutoff.get(9, -1)
    }
    confirmed = {p["id"] for _, k, p in rows if k == "cancel_ack"}
    receipt = {
        "prefix": "",
        "count": 0,
        "intended": "",
        "typing_cut": False,
        "late_presses": 0,
        "token_cut": bool(second & first & revoked & confirmed),
        "in_between": sum(1 for k in acts if k in second),
        "cancelled_executed": len(set(acts) & revoked),
    }
    if partial:
        ensure(len(partial) == 1, "several first interruptions")
        t, cut = partial[0]
        sent = cut["characters_sent"]
        line = acts[cut["id"]]["args"][0]
        receipt.update(
            prefix=line[:sent],
            count=sent,
            intended=line,
            typing_cut=0 < sent < len(line),
            ack_ms=round(1000 * (t - cutoff[5]), 2),
        )
        if cut["last_press"] is not None:
            receipt["margin_ms"] = round(1000 * (cutoff[5] - cut["last_press"]), 2)
    for _, k, p in rows:
        if (
            k in ("interrupted", "executed")
            and p["last_press"] is not None
            and p["last_press"] > cutoff[p["seq"] + 1]
        ):
            receipt["late_presses"] += 1
    receipt["partial_sent"] = (
        bool(receipt["prefix"])
        and {8, 12, 16} <= {q["seq"] for q in tickets.values()}
        and all(
            any(f.get("sent") == receipt["prefix"] for f in q.get("partial", []))
            for q in tickets.values()
            if q["seq"] in (8, 12, 16)
        )
    )
    return receipt


def audit(root):
    base = Path(root)
    plan = read(base / "design.json")
    name, order, locked, target, original = SCHEDULE[base.name[-1]]
    ensure(
        plan == {"plan": design(name), "order": order, "pointer": True}
        and seal(name) == locked,
        "changed stimulus",
    )
    ensure(
        read(base / "backend.json")
        == {
            "event": "ready",
            "backend": "Inkling",
            "binary": "realtime23",
            "mode": MODE,
        },
        "wrong model",
    )
    ensure(inspect(base)["resets"] == 2, "incomplete sequence")
    results = {}
    for side in ("left", "right"):
        item = base / ("work" + side)
        audit = verify(item)
        events = [
            json.loads(r) for r in (item / "events.jsonl").read_text().splitlines()
        ]
        tasks = trace(events, plan["plan"])
        triggers = read(item / "stimulus.json")
        ensure(
            len(tasks) == len(triggers) == 4
            and events[-1][1] == "end"
            and sum(k == "input" for _, k, p in events) == 17,
            "partial messages",
        )
        ensure(
            all(
                t[:3] == [4 * (i + 1), i, plan["plan"]["lines"][i][1]]
                for i, t in enumerate(triggers)
            ),
            "delivery order",
        )
        shots, hashes = screens(item, events, tasks)
        record = receipts(events)
        ensure(
            record["cancelled_executed"] == 0
            and record["late_presses"] == 0
            and audit["after_cancel"] == 0,
            "stale action",
        )
        stored = content(item / "home" / "Referencia.txt")
        results[side] = record | {
            "shots": shots,
            "hashes": hashes,
            "events": fingerprint(item / "events.jsonl"),
            "stimulus": fingerprint(item / "stimulus.json"),
            "triggers": [t[3] for t in triggers],
            "closed": [q["close"] for q in tasks],
            "saved": stored in (target.encode(), (target + "\n").encode()),
            "untouched": consumed(item, original),
            "frames": audit["frames"],
            "queries": audit["queries"],
            "seconds": round(events[-1][0] - events[0][0], 2),
        }
    return results


def review(root):
    rows = audit(root)
    for side, v in rows.items():
        print(side, v["prefix"], v["triggers"], v["closed"], v["saved"], v["untouched"])
    fname = Path(str(root) + ".redirect.json")
    fname.write_text(json.dumps(rows, indent=2) + "\n")


def observe(root, *values):
    # Per side: whether prefix was present; confirmed history at the third and final checkpoints.
    ensure(
        len(values) == 6
        and all(x in ("_", "ok") for x in values[::3])
        and all(
            v == "_" or (v.isdigit() and len(v) < 10)
            for i, v in enumerate(values)
            if i % 3
        ),
        "bad observation",
    )
    rows = audit(root)
    target = SCHEDULE[Path(root).name[-1]][3]
    checked = {}
    for n, (side, row) in enumerate(rows.items()):
        p, a, b = values[3 * n : 3 * n + 3]
        record = row | {
            "seen": [p, a, b],
            "prefix_verified": p == "ok" and row["typing_cut"],
            "math": a == b == target,
        }
        record["complete"] = (
            all(
                record[k]
                for k in (
                    "typing_cut",
                    "prefix_verified",
                    "partial_sent",
                    "token_cut",
                    "saved",
                    "untouched",
                    "math",
                )
            )
            and not record["in_between"]
            and record["triggers"][:2] == ["typing", "token"]
            and record["intended"]
            in design(SCHEDULE[Path(root).name[-1]][0])["lines"][0][0]
        )
        checked[side] = record
        print(
            side,
            record["complete"],
            record["count"],
            record.get("margin_ms"),
            record["math"],
            record["saved"],
        )
    with Path(str(root) + ".redirect.reading.json").open("x") as f:
        json.dump(checked, f, indent=2)


def summary(base):
    rows = []
    for suffix in SCHEDULE:
        group = Path(base) / ("xmasReaim" + suffix)
        observed = read(group.with_suffix(".redirect.reading.json"))
        current = audit(group)
        for side, proof in current.items():
            r = observed[side]
            ensure(all(r[k] == v for k, v in proof.items()), "changed evidence")
            rows.append(r)
    print(
        {
            key: round(sum(r[key] for r in rows), 3)
            for key in (
                "count",
                "typing_cut",
                "prefix_verified",
                "token_cut",
                "partial_sent",
                "late_presses",
                "in_between",
                "saved",
                "untouched",
                "math",
                "complete",
                "frames",
                "queries",
                "seconds",
            )
        }
    )
    print("both DONE", sum(q["closed"][-2:] == ["done", "done"] for q in rows))


if __name__ == "__main__":
    {"review": review, "observe": observe, "summary": summary}[sys.argv[1]](
        *sys.argv[2:]
    )
