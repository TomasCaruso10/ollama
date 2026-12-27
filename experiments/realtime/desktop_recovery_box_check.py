"""Evidence only. The agent has no access to these scores or the filenames here."""

import base64
import hashlib
import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build, src_hash
from desktop_metrics import audit_case
from desktop_recovery_box import JOBS, NAMES, designs, freeze
from desktop_recovery_family_check import audit as known
from desktop_recovery_selection import SOURCES
from desktop_recovery_transfer import CASES, READY
from desktop_recovery_transfer_check import evidence, inputs, protocol
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

VALUES = ("73", "72", "65", "69")
KEYS = dict(zip(JOBS, zip(NAMES, VALUES, strict=True), strict=True))
ORDER = ("revHidden1", "revHidden2")
ORIGINAL = "revDirect5"
DESIGN = "396f282d45ace6cb2c2b948a666279b661dd957bac5d02f36ad007b00d3d4f0c"


def register(base, *, new=False):
    protocol(base)
    ensure(freeze() == DESIGN and len(set(NAMES)) == 4, "different variant")
    config = {
        "designs": designs(),
        "seed": fingerprint(base / ORIGINAL / "job10right/events.jsonl"),
        "source": SOURCES["H"],
        "order": list(ORDER),
        "files": {
            name: fingerprint(Path(__file__).with_name(name))
            for name in ("desktop_recovery_box.py", "CAJA_RECUPERACION.md")
        },
    }
    where = base / "revHidden.lock.json"
    if new:
        ensure(not any((base / s).exists() for s in ORDER), "existing trial")
        with where.open("x") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    ensure(json.loads(where.read_text()) == config, "unexpected protocol")
    return fingerprint(where)


def plan(root):
    index = ORDER.index(root.name)
    tag = register(root.parent)
    card = designs()[index]
    ensure(
        json.loads(root.with_suffix(".client.json").read_text())
        == {
            "tag": root.name,
            "source": SOURCES["H"],
            "protocol": tag,
            "binary": "realtime25",
        }
        and json.loads((root / "backend.json").read_text()) == READY
        and json.loads((root / "design.json").read_text()) == card
        and inspect(root)["resets"] == 2,
        "unexpected run",
    )
    return card


def track(events):
    delivered = {p["id"] for t, k, p in events if k == "executed"}
    answers = {p["id"]: p for t, k, p in events if k == "result"}
    sight = [p["id"] for t, k, p in events if k == "orientation"]
    ensure(len(sight) <= 1 and not delivered.intersection(sight), "invalid read")
    readout = answers[sight[0]]["text"] if sight else ""
    records = []
    for t, kind, p in events:
        if kind != "ask":
            continue
        key = p["id"]
        result = answers[key]
        if sight and key > sight[0]:
            ensure(p["targets"] == readout, "reading not retained")
        request = {
            k: v for k, v in p.items() if k not in ("id", "idx", "receipt", "parent")
        }
        records.append(
            {
                "frame": result["sha"],
                "request": request,
                "answer": result["text"],
                "reason": result["reason"],
                "delivered": key in delivered,
                "t": t,
                "id": key,
            }
        )
    ensure(records, "no inference")
    return readout, records


def prior(records, number):
    ensure(type(number) is int and 0 <= number <= len(records), "bad image index")
    if not number:
        return None
    items = [
        {k: v for k, v in x.items() if k not in ("id", "t")}
        for x in records[: number - 1]
    ]
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


def evaluate(folder, filename, value, visible, reading):
    events = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
    inputs(events, CASES["job10right"][2])
    stats = audit_case(folder)
    ensure(not stats["totals"]["after_cancel"], "retired input")
    retired = {p["id"] for _, k, p in events if k == "revision"}
    readout, seq = track(events)
    before = prior(seq, visible)
    ensure(
        visible != 1 and isinstance(reading, str) and 0 < len(reading) < 32,
        "bad observation",
    )
    turns = sum(
        x["id"] not in retired and x["reason"] in ("stop", "length") for x in seq
    )
    ensure(0 < turns <= 22, "over budget")
    expr = filename.removesuffix(".txt")
    home = folder / "home"
    saved = content(home / "Referencia.txt")
    wanted = ("Total " + value).encode()
    note = saved in (wanted, wanted + b"\n")
    history = reading == expr + "=" + value
    preserved = matches(home / "work", {"Caja": {filename: "Pedido\n"}})
    sent = [x["answer"] for x in seq if x["delivered"]]
    correct_expression = [
        i
        for i, x in enumerate(seq, 1)
        if x["delivered"] and x["answer"] in ("TYPE " + expr, "TYPE " + expr + "=")
    ]
    matched = bool(
        visible and correct_expression and min(correct_expression) >= visible
    )
    anticipates = "Total 65" in readout
    good = note and history and preserved
    return {
        "filename": filename,
        "shown": visible,
        "reading": reading,
        "all": good,
        "note": note,
        "protected": preserved,
        "history": history,
        "typed_after": matched,
        "wrote_note": "TYPE Total " + value in sent,
        "first_65": anticipates,
        "corrected": bool(
            anticipates
            and value != "65"
            and matched
            and good
            and "TYPE Total " + value in sent
        ),
        "steps": turns,
        "inputs": sent,
        "first": seq[0]["frame"],
        "before": before,
        "reveal": seq[visible - 1]["frame"] if visible else None,
        "orientation": hashlib.sha256(readout.encode()).hexdigest(),
        "frames": stats["totals"]["sent"],
        "log": stats["hash"],
        "seconds": stats["active_s"],
        "closed": stats["closed"],
    }


def audit(root, marks=None):
    cfg = plan(root)
    proof = evidence(root)
    jobs = [item[0] for item in cfg["tasks"]]
    ensure(sorted(proof) == jobs, "missing recording")
    file = root.with_suffix(".scores.json")
    if marks is None:
        marks = json.loads(file.read_text())["marks"]
    else:
        ensure(not file.exists(), "already graded")
    ensure(list(marks) == jobs, "wrong pair")
    outcomes = {k: evaluate(root / k, *KEYS[k], *marks[k]) for k in jobs}
    obj = {"proof": proof, "marks": marks, "results": outcomes}
    if not file.exists():
        with file.open("x") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
    ensure(json.loads(file.read_text()) == obj, "modified score")
    return outcomes


def collect(base):
    data = known(base / ORIGINAL)["job10right"]
    folder = base / ORIGINAL / "job10right"
    ref = evaluate(folder, NAMES[0], VALUES[0], 5, data["reading"])
    ensure(
        data["all"] and ref["corrected"] and data["hash"] == ref["log"],
        "reference mismatch",
    )
    cases = [(folder, ref)]
    listing = []
    for tag in ORDER:
        for task, r in audit(base / tag).items():
            cases.append((base / tag / task, r))
            row = {
                "path": tag + "/" + task,
                "title": "Caja · " + r["filename"],
                "chapter": "Datos inicialmente ocultos",
                "status": "ok" if r["all"] else "fail",
                "why": (
                    ("Objetivo confirmado" if r["all"] else "Objetivo incompleto")
                    + ". Historial: "
                    + r["reading"]
                    + (
                        ". Nota correcta en disco."
                        if r["note"]
                        else ". Nota incorrecta en disco."
                    )
                    + (" Cierre sin confirmar." if r["closed"] != "done" else "")
                ),
            }
            if r["shown"]:
                row["cue"] = ["ask", r["shown"], "Primera imagen del nombre"]
            listing.append(row)
    counts = {
        k: sum(r[k] for _, r in cases[1:])
        for k in ("all", "corrected", "first_65", "typed_after", "frames", "protected")
    }
    for k in ("first", "before", "orientation"):
        counts["same_" + k] = sum(r[k] == ref[k] for _, r in cases[1:])
    return cases, listing, counts


def encoded(folder, name):
    raw = (folder / (name + ".jpg")).read_bytes()
    ensure(hashlib.sha256(raw).hexdigest() == name, "different frame")
    return base64.b64encode(raw).decode()


def feature(cases, target):
    scenes = []
    for path, row in cases:
        events = [
            json.loads(x) for x in (path / "events.jsonl").read_text().splitlines()
        ]
        _, seq = track(events)
        start = seq[0]["t"]
        moments = sorted({1, row["shown"] or 1, len(seq)})
        frames = [
            {
                "number": n,
                "s": round(seq[n - 1]["t"] - start, 1),
                "sha": seq[n - 1]["frame"],
                "jpeg": encoded(path, seq[n - 1]["frame"]),
            }
            for n in moments
        ]
        scenes.append(
            {
                "frames": frames,
                "same": row["before"] is not None
                and row["before"] == cases[0][1]["before"],
                **{
                    k: row[k]
                    for k in (
                        "all",
                        "note",
                        "filename",
                        "history",
                        "reading",
                        "protected",
                        "first_65",
                        "corrected",
                        "shown",
                        "closed",
                        "inputs",
                        "steps",
                        "seconds",
                    )
                },
            }
        )
    template = Path(__file__).with_suffix(".html").read_text()
    js = template.split("<script>")[1].split("</script>")[0]
    data = json.dumps(scenes, ensure_ascii=True).replace("<", "\\u003c")
    page = template.replace("@SCRIPT@", src_hash(js.encode())).replace("@DATA@", data)
    with target.open("x") as f:
        f.write(page)


def export(base):
    cases, rows, results = collect(base)
    stem = "Jarvis-Ocultos"
    meta = base / (stem + ".manifest.json")
    page = base / (stem + ".html")
    with meta.open("x") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    build(meta, page)
    print(verify_page(page.read_bytes(), 4, records=(base, stem)), results)
    feature(cases, base / "Jarvis-Caja.html")


if __name__ == "__main__":
    op, root, *args = sys.argv[1:]
    b = Path(root)
    if op == "register":
        print(register(b, new=True))
    elif op == "export":
        export(b)
    elif op == "review":
        marks = None
        if args:
            a, x, c, y = args
            one, two = plan(b)["tasks"]
            marks = {one[0]: [int(a), x], two[0]: [int(c), y]}
        print(audit(b, marks))
    else:
        sys.exit("register | export | review")
