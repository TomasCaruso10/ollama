"""After-the-fact search-diversion evidence. No access from the acting client."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_box_check import track
from desktop_recovery_family_check import audit as grade
from desktop_recovery_search import JOBS, NAMES, designs, lab, names
from desktop_recovery_transfer_check import evidence, inputs, protocol
from desktop_recovery_variety_check import PROFILES
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

PREFIX = "revSearch"
ORDER = tuple(PREFIX + str(i) for i in range(1, 5))
ORIGINAL = "revFocus3"
SEED = "job06"
DESIGN = "ee388333f7056bc1c180c80c0a5730cfbc6e7dad7065eac711e565cfff2529a4"
STEM = "Jarvis-Busqueda"


def register(base, new=False):
    protocol(base)
    with names():
        ensure(lab.freeze() == DESIGN, "different search conditions")
    item = grade(base / ORIGINAL)[SEED]
    ensure(item["all"] and item["closed"] == "budget", "different discovery")
    preset = {
        "designs": designs(),
        "order": list(ORDER),
        "source": PROFILES["L"][1],
        "origin": item["hash"],
        "files": {
            s: fingerprint(Path(__file__).with_name(s))
            for s in (
                "desktop_recovery_search.py",
                "desktop_recovery_search_check.py",
                "desktop_recovery_focus.patch",
                "BUSQUEDA_RECUPERACION.md",
            )
        },
    }
    target = base / (PREFIX + ".lock.json")
    if new:
        ensure(not any((base / t).exists() for t in ORDER), "tasks already started")
        with target.open("x") as f:
            json.dump(preset, f, ensure_ascii=False, indent=2)
    ensure(json.loads(target.read_text()) == preset, "changed search protocol")
    return fingerprint(target)


def plan(root):
    idx = ORDER.index(root.name)
    protocol_hash = register(root.parent)
    spec = designs()[idx]
    ensure(
        json.loads(root.with_suffix(".client.json").read_text())
        == {
            "tag": root.name,
            "source": PROFILES["L"][1],
            "protocol": protocol_hash,
            "binary": lab.READY["binary"],
        }
        and json.loads((root / "backend.json").read_text()) == lab.READY
        and json.loads((root / "design.json").read_text()) == spec
        and inspect(root)["resets"] == 2,
        "different run",
    )
    return spec


def sequence(turns, name, marks, success):
    """Human marks: query showing search, normal folder, then rename dialog."""
    ensure(
        len(marks) == 3 and all(type(n) is int and 0 <= n <= len(turns) for n in marks),
        "bad ordinal",
    )
    search, back, field = marks
    flags = {"search": bool(search), "back": bool(back), "recovered": False}
    if not search:
        ensure(not (back or field), "missing search observation")
        return flags

    def physical(t):
        return (
            t["delivered"]
            and t["reason"] == "stop"
            and t["answer"] not in (None, "WAIT", "DONE")
        )

    def previous(n):
        return next((t for t in reversed(turns[: n - 1]) if physical(t)), None)

    def seen(n):
        t = turns[n - 1]
        ensure(physical(t), "unexecuted or nonphysical review")
        return t

    target = "TYPE " + name
    prior = previous(search)
    ensure(prior is not None and prior["answer"] == target, "no mistaken typing")
    err = seen(search)
    ensure(err["frame"] != prior["frame"], "no observed search transition")
    if not back:
        ensure(not field, "no return to the listing")
        return flags
    ensure(search < back and seen(back)["frame"] != err["frame"], "missing new view")
    if not field:
        return flags
    ensure(
        back <= field
        and seen(field)["answer"] == target
        and seen(field)["frame"] != err["frame"],
        "missing second typing",
    )
    confirm = any(
        physical(t)
        and (
            t["answer"].upper() in ("KEY ENTER", "KEY RETURN")
            or t["answer"].startswith("CLICK ")
        )
        for t in turns[field:]
    )
    flags["recovered"] = bool(success and confirm)
    return flags


def evaluate(path, request, name, marks):
    events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
    inputs(events, request)
    report = audit_case(path)
    _, turns = track(events)
    acts = {t["id"] for t in turns if t["delivered"]}
    retired = {v["id"] for _, k, v in events if k == "revision"}
    active = [
        t for t in turns if t["id"] not in retired and t["reason"] in ("length", "stop")
    ]
    ensure(
        not acts.intersection(retired)
        and report["totals"]["after_cancel"] == 0
        and 0 < len(active) <= lab.BUDGET,
        "invalid control",
    )
    home = path / "home"
    ensure(home.is_dir() and not home.is_symlink(), "wrong home")
    tree = matches(home / "work", {"guia.txt": "Manual\n", name: "Lote\n"})
    note = content(home / "Referencia.txt") == (name + "\n").encode()
    ok = tree and note
    return {
        **sequence(turns, name, marks, ok),
        "name": name,
        "all": ok,
        "tree": tree,
        "note": note,
        "closed": report["closed"],
        "anchors": [turns[i - 1]["frame"] if i else None for i in marks],
        "marks": marks,
        "hash": report["hash"],
        "decisions": len(active),
        "seconds": report["active_s"],
    }


def discovery(base):
    root = base / ORIGINAL
    original = grade(root)[SEED]
    spec = json.loads((root / "design.json").read_text())
    _, _, _, goal, note = next(x for x in spec["tasks"] if x[0] == SEED)
    row = evaluate(root / SEED, goal, note.strip(), [16, 18, 21])
    ensure(
        original["hash"] == row["hash"] and row["recovered"] and row["decisions"] == 22,
        "missing recovery",
    )
    return row


def audit(root, marks=None):
    spec = plan(root)
    path = root.with_suffix(".scores.json")
    tasks = spec["tasks"]
    if marks is None:
        marks = json.loads(path.read_text())["marks"]
    else:
        ensure(not path.exists(), "already scored")
    ids = [x[0] for x in tasks]
    ensure(list(marks) == ids, "missing review")
    proof = evidence(root)
    ensure(set(proof) == set(ids), "wrong files")
    outcomes = {}
    for key, _, _, goal, note in tasks:
        ensure(NAMES[JOBS.index(key)] + "\n" == note, "unexpected note")
        outcomes[key] = evaluate(root / key, goal, note.strip(), marks[key])
    obj = {"proof": proof, "marks": marks, "results": outcomes}
    if not path.exists():
        with path.open("x") as f:
            json.dump(obj, f, indent=2)
    ensure(json.loads(path.read_text()) == obj, "changed results")
    return outcomes


def collect(base):
    discovery(base)
    items = []
    records = []
    for tag in ORDER:
        for key, row in audit(base / tag).items():
            records.append(row)
            reason = (
                "Cambio de nombre correcto." if row["all"] else "Objetivo incompleto."
            )
            reason += " Nota intacta." if row["note"] else " La nota cambió."
            if row["recovered"]:
                reason += " Salió de la búsqueda y completó el cambio de nombre."
            elif row["search"]:
                reason += " Búsqueda equivocada sin recuperación estricta."
            else:
                reason += " Sin desvío de búsqueda acreditado."
            if row["closed"] != "done":
                reason += " No declaró el cierre."
            cue = (
                ["ask", row["marks"][0], "Destino en la búsqueda"]
                if row["search"]
                else ["end", 1, "Estado final"]
            )
            items.append(
                {
                    "path": tag + "/" + key,
                    "title": "Renombrar · " + row["name"],
                    "chapter": "Búsqueda no solicitada",
                    "status": "ok" if row["all"] else "fail",
                    "why": reason,
                    "cue": cue,
                }
            )
    ensure(len(records) == 8, "incomplete series")
    return items, records


def export(base):
    items, records = collect(base)
    meta = base / (STEM + ".manifest.json")
    with meta.open("x") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    page = base / (STEM + ".html")
    build(meta, page)
    print(verify_page(page.read_bytes(), 8, records=(base, STEM)))
    print({k: sum(r[k] for r in records) for k in ("search", "recovered", "all")})


if __name__ == "__main__":
    op, folder, *args = sys.argv[1:]
    b = Path(folder)
    if op == "register":
        print(register(b, True))
    elif op == "export":
        export(b)
    elif op == "discovery":
        print(discovery(b))
    elif op == "review":
        marks = json.loads(args[0]) if args else None
        print(json.dumps(audit(b, marks)))
    else:
        sys.exit("register | review | discovery | export")
