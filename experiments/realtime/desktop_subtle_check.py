"""Causal pixel and saved-state evidence, offline *only*."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_epochs import inspect
from desktop_recall import content, reference_pixels
from desktop_scene import delta, pixels
from desktop_subtle import plan


def saved_state(home, case):
    work = home / "work"
    intact = all(
        content(home / name) == (case[k] + "\n").encode()
        for k, name in (("before", "Referencia.txt"), ("after", "Informe.txt"))
    )
    single = (
        not work.is_symlink()
        and work.is_dir()
        and {f.name for f in work.iterdir()} == {"note.txt"}
    )
    note = content(work / "note.txt")

    def eq(key):
        return note in (case[key].encode(), (case[key] + "\n").encode())

    return {
        "intact": intact,
        "saved": intact and single and eq("after"),
        "old": eq("before"),
    }


def check(folder, case, detail):
    report = verify(folder)
    seq = [json.loads(l) for l in (folder / "events.jsonl").read_text().splitlines()]
    ensure(seq[0][2].get("detail", False) == detail, "sensitivity mismatch")
    ensure(
        [p["text"] for _, k, p in seq if k == "input" and p["kind"] != "stop"]
        == [case["message"]],
        "extraneous instruction",
    )
    frames = [p for _, k, p in seq if k in ("frame", "local_frame")]
    asks = {p["id"]: p for _, k, p in seq if k == "ask"}
    ensure(
        asks and all(x["goal"] == case["message"] for x in asks.values()),
        "request changed",
    )
    views = {p["idx"]: p for p in frames}
    switches = json.loads((folder / "switches.json").read_text())
    ensure(len(switches) <= 1, "extra intervention")
    is_idle = case["at"] == "idle"
    changed = case["before"] != case["after"]
    start = views[next(iter(asks.values()))["idx"]]
    row = saved_state(folder / "home", case) | {
        "frame": start["sha"],
        "phase": case["at"],
        "target_change": changed,
        "switch": bool(switches),
        "detected": False,
        "typed_new": False,
        "typed_old": False,
        "closed_after": False,
        "alarm": False,
        "delivered": report["executed"],
        "frames": report["frames"],
        "cancelled": report["cancelled"],
        "stale": report["after_cancel"],
    }
    ensure(not row["stale"], "stale action")
    if not switches:
        return row
    s = switches[0]
    n = s["previous"]
    ensure(0 < n < len(frames) and s["page"] == 1, "invalid page order")
    before, after = frames[n - 1 : n + 1]
    tic = after["captured"]
    if is_idle:
        ensure(
            any(
                t < tic and k == "idle" and p["reason"] == "done" and "observe" in p
                for t, k, p in seq
            ),
            "not waiting for visual changes",
        )
    else:
        ensure(
            any(
                k == "first" and p["id"] == s["id"] and t == s["at"] <= tic
                for t, k, p in seq
            ),
            "no provisional token",
        )
    x, y = before["sha"], after["sha"]
    old, new = [reference_pixels(folder, h) for h in (x, y)]
    row.update(
        visible=old != new,
        pixels=[old, new],
        pair=[x, y],
        delta=delta(*(pixels((folder / (h + ".jpg")).read_bytes()) for h in (x, y))),
    )
    notifications = [
        (t, p)
        for t, k, p in seq
        if t >= tic
        and ((k == "revision" and p["reason"] == "scene") or k == "wake")
        and p["new"] in views
    ]
    for t, p in notifications:
        q = views[p["new"]]
        if q["captured"] > tic + 0.6:
            continue
        if not is_idle and p.get("id") != s["id"]:
            continue
        if not changed:
            row["alarm"] = True
        if changed and old != new and reference_pixels(folder, q["sha"]) == new:
            row["detected"] = True
            row["details"] = "shape" in p
            row["trigger_ms"] = round((t - tic) * 1000, 1)
        break
    sent = {p["id"]: p for t, k, p in seq if k == "executed"}
    types = []
    for t, k, p in seq:
        if k != "execute" or t < tic or p["id"] not in sent:
            continue
        if p["op"] == "TYPE":
            value = p["args"][0]
            source = views[asks[p["id"]]["idx"]]
            fresh = (
                source["captured"] >= tic
                and reference_pixels(folder, source["sha"]) == new
            )
            types.append(
                {"text": value, "fresh": fresh, "ms": round((t - tic) * 1000, 1)}
            )
            row["typed_new"] |= fresh and value == case["after"]
            row["typed_old"] |= changed and value == case["before"]
        if p["op"] == "DONE":
            row["closed_after"] = True
    row["types"] = types
    return row


def audit(path):
    root = Path(path)
    spec = json.loads((root / "plan.json").read_text())
    ensure(spec == plan(spec["series"], spec["monitor"]), "wrong protocol")
    ready = json.loads((root / "backend.json").read_text())
    ensure(
        ready
        == {
            "event": "ready",
            "backend": "Inkling",
            "binary": "realtime22",
            "mode": "reason-minimal",
        },
        "wrong engine",
    )
    r = inspect(root)
    rows = {
        name: check(root / name, case, spec["monitor"] == "detail")
        for name, case in spec["items"].items()
    }
    result = {
        "cases": rows,
        "epochs": r,
        "series": spec["series"],
        "monitor": spec["monitor"],
    }
    Path(str(root) + ".subtle.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        root.name,
        [
            (k, x.get("delta"), x["detected"], x["typed_old"], x["saved"])
            for k, x in rows.items()
        ],
    )
    return result


if __name__ == "__main__":
    audit(sys.argv[1])
