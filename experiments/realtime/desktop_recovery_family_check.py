"""Compare additional clients on known or unseen fixtures, after each pair closes."""

import json
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_second import CASES, design, freeze
from desktop_recovery_transfer import READY, plan
from desktop_recovery_transfer_check import EXPECT, evidence, grade, inputs, protocol
from desktop_recovery_view import checkpoint
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

SECOND_LOCK = "90dfb3a5b1d02970e9eaa886aa37ef9fb2013592e01ad0ba631f04ff4b39ecfe"

# No output data enter a runner.
FRESH = {
    "job01": ("vela62.txt", "Cofre/vela62.txt"),
    "job02": ("93", "A1=93"),
    "job03left": ("77", "42+35=77"),
    "job04": (None, "-"),
    "job05": ("88", "136-48=88"),
    "job06": (None, "-"),
    "job07": (None, "A1=34,B1=67"),
    "job08right": (None, "43+28=71"),
    "job09": ("cima.txt nube.txt", "-"),
    "job10right": ("Total 59", "84-25=59"),
}
TREE = {
    "job04": {"Sur": {"rio.txt": "Agua\n"}, "mar.txt": "Sal\n"},
    "job06": {"guia.txt": "Manual\n", "sur66.txt": "Lote\n"},
    "job08right": {"guia.txt": "Manual\n", "71": {}},
}


def fresh_grade(home, key, screen, actions):
    _, files, _, ref = CASES[key]
    note, want = FRESH[key]
    ensure(home.is_dir() and not home.is_symlink(), "invalid home")
    allowed = (ref,) if note is None else (note, note + "\n")
    visible = screen == want
    if key == "job02":
        visible = (visible and "TYPE =31*3" in actions) or screen == "A1=93;=31*3"
    return {
        "tree": matches(home / "work", TREE.get(key, files)),
        "note": content(home / "Referencia.txt") in [s.encode() for s in allowed],
        "screen": visible,
    }


def verify_plan(base):
    protocol(base)
    p = base / "second.lock.json"
    ensure(fingerprint(p) == SECOND_LOCK, "different second set")
    info = json.loads(p.read_text())
    ensure(
        info["pairs"] == design() and info["design"] == freeze(),
        "different second design",
    )
    for f, d in info["files"].items():
        ensure(fingerprint(Path(__file__).with_name(f)) == d, "unlocked trial")
    return info["pairs"]


def get_plan(root):
    p = root.parent
    name = root.name
    prefix = name[:-1]
    preset = json.loads((p / (prefix + ".lock.json")).read_text())
    pair_no = int(name[-1])
    ensure(name == preset["order"][pair_no - 1] and 1 <= pair_no <= 5, "wrong pair")
    second = verify_plan(p)
    ensure(preset["data"] in ("known", "new"), "unknown set")
    new = preset["data"] == "new"
    from desktop_recovery_transfer import freeze as known_freeze

    ensure(
        preset["ready"] == READY
        and preset["design"] == (freeze() if new else known_freeze()),
        "mismatch in locked instructions",
    )
    spec = second[pair_no - 1] if new else plan(pair_no)
    ensure(json.loads((root / "design.json").read_text()) == spec, "unexpected layout")
    ensure(
        json.loads((root / "backend.json").read_text()) == READY, "unexpected engine"
    )
    attestation = json.loads(root.with_suffix(".client.json").read_text())
    if "segments" in attestation:
        from desktop_recovery_segment import split_receipts

        proof = attestation.pop("segments")
        ensure(proof == split_receipts(root, attestation), "invalid segmented run")
    else:
        ensure(not root.with_suffix(".startup.json").exists(), "unverified startup")
    ensure(
        attestation
        == {
            "tag": name,
            "protocol": fingerprint(p / (prefix + ".lock.json")),
            "source": preset["source"],
            "binary": READY["binary"],
        },
        "client fingerprint missing",
    )
    return spec, new


def evaluate(folder, key, goal, reading, new):
    events = [json.loads(s) for s in (folder / "events.jsonl").read_text().splitlines()]
    inputs(events, goal)
    stats = audit_case(folder)
    issued = {p["id"] for _, k, p in events if k == "executed"}
    revisions = {p["id"] for _, k, p in events if k == "revision"}
    results = [p for _, k, p in events if k == "result"]
    active = [
        p
        for p in results
        if p["reason"] in ("stop", "length") and p["id"] not in revisions
    ]
    ops = [p["text"] for p in results if p["id"] in issued]
    marks = [p["review"][0] for _, k, p in events if k == "reconsider"]
    ensure(
        0 < len(active) <= 22 and stats["totals"]["after_cancel"] == 0, "unsafe trace"
    )
    ensure(isinstance(reading, str) and 0 < len(reading) <= 55, "bad reading")
    score = (fresh_grade if new else grade)(folder / "home", key, reading, ops)
    return dict(
        score,
        all=all(score.values()),
        seconds=stats["active_s"],
        closed=stats["closed"],
        reading=reading,
        frames=stats["totals"]["sent"],
        decisions=len(active),
        hash=stats["hash"],
        cue=checkpoint(events),
        actions=ops,
        first=results[0]["sha"],
        invalid=marks.count("invalid"),
        read=any(k == "orientation" for _, k, _ in events),
        length=sum(p["reason"] == "length" for p in active),
    )


def audit(root, readings=()):
    spec, new = get_plan(root)
    if not root.with_suffix(".startup.json").exists():
        receipt = inspect(root)
        ensure(receipt["resets"] == 2, "two desktops")
    tasks = {r[0]: r[3] for r in spec["tasks"]}
    proof = evidence(root)
    ensure(set(tasks) == set(proof), "wrong evidence")
    label = root.with_suffix(".readings.json")
    file = root.with_suffix(".scores.json")
    if readings:
        ensure(
            len(readings) == 2 and not label.exists() and not file.exists(),
            "two first readings",
        )
        record = {"proof": proof, "readings": dict(zip(tasks, readings, strict=True))}
    else:
        record = json.loads(label.read_text())
    ensure(
        record["proof"] == proof and set(record["readings"]) == set(tasks),
        "sources changed",
    )
    result = {
        k: evaluate(root / k, k, goal, record["readings"][k], new)
        for k, goal in tasks.items()
    }
    if readings:
        for p, d in ((label, record), (file, result)):
            with p.open("x") as stream:
                json.dump(d, stream, ensure_ascii=False, indent=2)
    else:
        ensure(json.loads(file.read_text()) == result, "scores changed")
    return result


def manifest(base, group):
    preset = json.loads((base / (group + ".lock.json")).read_text())
    ensure(preset["order"] == [group + str(i) for i in range(1, 6)], "order changed")
    rows = []
    items = {}
    for tag in preset["order"]:
        for key, r in audit(base / tag).items():
            items[key] = r
            observation = "; pantalla: " + r["reading"] if r["reading"] != "-" else ""
            failures = [
                t
                for t, v in (
                    ("nota", r["note"]),
                    ("directorio", r["tree"]),
                    ("pantalla", r["screen"]),
                )
                if not v
            ]
            why = (
                "Objetivo completo"
                if not failures
                else "Sin cumplir: " + ", ".join(failures)
            )
            why += (
                observation + f". {r['decisions']} decisiones en {r['seconds']:.1f} s."
            )
            if not r["read"]:
                why += " Lectura inicial incompleta."
            elif r["closed"] != "done":
                why += " Sin confirmación final."
            rows.append(
                {
                    "path": tag + "/" + key,
                    "title": EXPECT[key][0].replace("Caja", "Cofre")
                    if preset["data"] == "new"
                    else EXPECT[key][0],
                    "chapter": "Tres aplicaciones"
                    if CASES[key][0] == "counter"
                    else "Dos aplicaciones",
                    "status": "ok" if r["all"] else "fail",
                    "why": why,
                    "cue": r["cue"],
                }
            )
    ensure(tuple(items) == tuple(CASES) and len(rows) == 10, "incomplete series")
    summary = {
        k: sum(x[k] for x in items.values())
        for k in ("all", "decisions", "frames", "length", "invalid", "read")
    }
    summary["done"] = sum(x["closed"] == "done" for x in items.values())
    summary["median_s"] = statistics.median(x["seconds"] for x in items.values())
    return rows, summary


def export(base, group, name):
    rows, summary = manifest(base, group)
    meta = base / (name + ".manifest.json")
    page = base / (name + ".html")
    with meta.open("x") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    build(meta, page)
    print(verify_page(page.read_bytes(), 10, records=(base, name)), summary)


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(Path(sys.argv[2]), *sys.argv[3:])
    else:
        print(json.dumps(audit(Path(sys.argv[1]), sys.argv[2:]), indent=2))
