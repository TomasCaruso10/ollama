"""Offline scoring and registration. Never imported by a running desktop."""

import json
import sys
from pathlib import Path

import desktop_recovery_portfolio as held
import desktop_recovery_variety_check as practice
from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_box_check import track
from desktop_recovery_transfer import READY
from desktop_recovery_transfer_check import evidence, inputs
from desktop_recovery_view import checkpoint
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

PREVIOUS = "16d047303481e7ffccbc5053fec074abab8dcfdc6c6004855d3daccf76189e25"
PROFILES = {
    "L": ("revNovel", practice.PROFILES["L"][1]),
    "R": (
        "revReceipt",
        "d9b10ed389f83b8749184bb74eb5a7afe26ec1a5f956d0b2d85094d7bdafaa8a",
    ),
    "S": (
        "revSpanish",
        "557077ce42a8ddb1db5d1c748dfeffe0a9a355fd8a522ebd0a5fb360f19730c4",
    ),
}
FINAL = "revPortfolio"
PLAYLISTS = {"R": "Jarvis-Posicion", "S": "Jarvis-Idioma", "P": "Jarvis-Encargos"}
TARGETS = {
    "job01": ("Nombre completo en Avisos", "cedro86.txt", "Avisos/cedro86.txt"),
    "job02": ("Fórmula y texto", "Total 66", "A1=66"),
    "job03left": ("Resta del documento", "42", "76-34=42"),
    "job04": ("Traslado selectivo", None, "-"),
    "job05": ("Multiplicación y guardado", "108", "18*6=108"),
    "job06": ("Nombre según la nota", None, "-"),
    "job07": ("Primera fila confirmada", None, "A1=47,B1=62"),
    "job08right": ("Carpeta con el resultado", None, "82-35=47"),
    "job09": ("Inventario inverso", "zanja.txt campo.txt", "-"),
    "job10right": ("Operación dentro de Vales", "Monto 83", "24+59=83"),
}
TREES = {
    "job04": {"junco.txt": "Ficha\n", "Salida": {"costa.txt": "Parte\n"}},
    "job06": {"humo83.txt": "Mapa\n", "turno.txt": "Control\n"},
    "job08right": {"parte.txt": "Registro\n", "47": {}},
}
ORDER = [(letter, i) for i in range(1, 6) for letter in ("RS" if i % 2 else "SR")]


def load(p):
    return json.loads(p.read_text())


def seal(path, record, new):
    if new:
        with path.open("x") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)
    ensure(load(path) == record, "record differs from its original: " + path.name)
    return fingerprint(path)


def register(base, new=False):
    ensure(
        fingerprint(base / "revNovel.lock.json") == PREVIOUS
        and practice.selection(base)["winner"] == "L",
        "unexpected old selection",
    )
    ensure(list(held.CASES) == list(TARGETS) == list(practice.CASES), "different tasks")
    refs = {
        name: fingerprint(Path(__file__).with_name(name))
        for name in (
            "HISTORIAL_RECUPERACION.md",
            "desktop_recovery_receipt.patch",
            "desktop_recovery_spanish.patch",
            "desktop_recovery_portfolio.py",
            "desktop_recovery_portfolio_check.py",
            "desktop_reflect.py",
            "desktop_reactive.py",
            "desktop_recovery_variety.py",
            "desktop_recovery_variety_check.py",
            "desktop_recovery_second.py",
            "desktop_recovery_transfer.py",
            "desktop_run.py",
            "desktop_actions.py",
            "desktop_tandem.py",
        )
    }
    prior = {
        p: fingerprint(base / p)
        for p in ("revNovel" + str(i) + ".scores.json" for i in range(1, 6))
    }
    if new:
        for prefix in ("revReceipt", "revSpanish", FINAL):
            ensure(
                not any((base / (prefix + str(i))).exists() for i in range(1, 6)),
                "already started",
            )
    data = {
        "profiles": {k: list(v) for k, v in PROFILES.items()},
        "files": refs,
        "prior": prior,
        "development": practice.design(),
        "validation": held.design(),
        "order": [list(e) for e in ORDER],
    }
    return seal(base / "portfolio.lock.json", data, new)


def choose(rows):
    ensure(set(rows) == set(PROFILES), "missing profile")
    stats = {}
    for key, series in rows.items():
        ensure(list(series) == list(held.CASES), "incomplete comparison")
        stats[key] = {
            "protected": sum(bool(x["protected"]) for x in series.values()),
            "all": sum(x["all"] for x in series.values()),
            "both": sum(x["all"] and x["closed"] == "done" for x in series.values()),
            "false": sum(
                not x["all"] and x["closed"] == "done" for x in series.values()
            ),
        }

    def rank(key):
        s = stats[key]
        return (
            s["protected"],
            -s["all"],
            -s["both"],
            s["false"],
            list(PROFILES).index(key),
        )

    return min(PROFILES, key=rank), stats


def plan(root):
    base, prefix, n = root.parent, root.name[:-1], root.name[-1]
    ensure(n in "12345" and len(n) == 1, "bad pair")
    lock = fingerprint(base / "portfolio.lock.json")
    info = load(base / "portfolio.lock.json")
    ensure(
        info["profiles"] == {k: list(v) for k, v in PROFILES.items()},
        "incorrect sources",
    )
    if prefix == FINAL:
        file = base / (FINAL + ".lock.json")
        choice = load(file)
        winner, stats = choose(choice["rows"])
        ensure(
            choice["protocol"] == lock
            and choice["winner"] == winner
            and choice["stats"] == stats,
            "bad choice",
        )
        source = PROFILES[winner][1]
        lock = fingerprint(file)
        spec = held.design()[int(n) - 1]
        group = "validation"
    else:
        ensure(prefix in ("revReceipt", "revSpanish"), "unknown profile")
        source = next(sig for label, sig in PROFILES.values() if label == prefix)
        spec = practice.design()[int(n) - 1]
        group = "development"
    ensure(
        info[group][int(n) - 1] == spec and load(root / "design.json") == spec,
        "wrong design",
    )
    expected = {
        "tag": root.name,
        "source": source,
        "protocol": lock,
        "binary": READY["binary"],
    }
    ensure(
        load(root.with_suffix(".client.json")) == expected
        and load(root / "backend.json") == READY
        and inspect(root)["resets"] == 2,
        "unexpected client or resets",
    )
    return spec


def damage(home, key, validation):
    cases, targets = (
        (held.CASES, TARGETS) if validation else (practice.CASES, practice.TARGETS)
    )
    _, files, _, note = cases[key]
    changed = []
    if targets[key][1] is None and content(home / "Referencia.txt") != note.encode():
        changed.append("Referencia.txt")
    skip = (
        {"job04": "costa.txt", "job06": "ruta.txt"}
        if validation
        else {"job04": "faro.txt", "job06": "cinta.txt"}
    ).get(key)

    def walk(folder, tree, prefix=""):
        for name, item in tree.items():
            if not prefix and name == skip:
                continue
            p = folder / name
            if isinstance(item, dict):
                if p.is_symlink() or not p.is_dir():
                    changed.append(prefix + name)
                else:
                    walk(p, item, prefix + name + "/")
            elif content(p) != item.encode():
                changed.append(prefix + name)

    walk(home / "work", files)
    return changed


def grade(home, key, reading, actions):
    ensure(home.is_dir() and not home.is_symlink(), "bad home")
    _, files, _, original = held.CASES[key]
    _, value, expected = TARGETS[key]
    notes = (original,) if value is None else (value, value + "\n")
    visible = reading == expected
    if key == "job02":
        visible = (visible and "TYPE =39+27" in actions) or reading == "A1=66;=39+27"
    return {
        "note": content(home / "Referencia.txt") in tuple(s.encode() for s in notes),
        "tree": matches(home / "work", TREES.get(key, files)),
        "screen": visible,
    }


def audit(root, readings=()):
    spec = plan(root)
    validation = root.name[:-1] == FINAL
    keys = [task[0] for task in spec["tasks"]]
    observed = evidence(root)
    out = root.with_suffix(".scores.json")
    if readings:
        ensure(len(readings) == 2 and not out.exists(), "two new readings only")
        views = dict(zip(keys, readings, strict=True))
    else:
        views = load(out)["readings"]
    ensure(
        list(views) == keys and set(observed) == set(keys) and len(keys) == 2,
        "wrong episodes",
    )
    reports = {}
    for key, _, _, goal, _ in spec["tasks"]:
        path = root / key
        events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
        inputs(events, goal)
        stats = audit_case(path)
        _, turns = track(events)
        cancelled = {v["id"] for _, k, v in events if k == "revision"}
        actions = [t["answer"] for t in turns if t["delivered"]]
        steps = sum(
            t["id"] not in cancelled and t["reason"] in ("length", "stop")
            for t in turns
        )
        ensure(
            0 < steps <= spec["budget"] and not stats["totals"]["after_cancel"],
            "invalid budget or action",
        )
        ensure(
            all(t["id"] not in cancelled for t in turns if t["delivered"]),
            "revoked action",
        )
        view = views[key]
        ensure(
            isinstance(view, str) and 0 < len(view) <= 55 and view.isprintable(),
            "bad observation",
        )
        grade_fn = grade if validation else practice.grade
        result = grade_fn(path / "home", key, view, actions)
        changed = damage(path / "home", key, validation)
        ok = all(result.values())
        ensure(not (ok and changed), "unprotected grade")
        reports[key] = {
            **result,
            "all": ok,
            "protected": changed,
            "closed": stats["closed"],
            "first": turns[0]["frame"],
            "cue": checkpoint(events),
            "steps": steps,
            "actions": actions,
            "seconds": stats["active_s"],
            "frames": stats["totals"]["sent"],
            "hash": stats["hash"],
        }
    seal(
        out, {"proof": observed, "readings": views, "reports": reports}, bool(readings)
    )
    return reports


def group(base, label):
    result = {}
    for n in range(1, 6):
        prefix = FINAL if label == "P" else PROFILES[label][0]
        root = base / (prefix + str(n))
        if label == "L":
            older = practice.audit(root)["reports"]
            for key, r in older.items():
                events = list(
                    map(
                        json.loads,
                        (root / key / "events.jsonl").read_text().splitlines(),
                    )
                )
                r["first"] = track(events)[1][0]["frame"]
                r["protected"] = damage(root / key / "home", key, False)
        else:
            older = audit(root)
        ensure(not set(result).intersection(older), "duplicate")
        result.update(older)
    ensure(list(result) == list(held.CASES), "missing task")
    return result


def select(base, new=False):
    lock = register(base)
    if new:
        ensure(
            not any((base / (FINAL + str(i))).exists() for i in range(1, 6)),
            "already evaluated",
        )
    rows = {k: group(base, k) for k in PROFILES}
    winner, stats = choose(rows)
    data = {
        "protocol": lock,
        "rows": rows,
        "winner": winner,
        "stats": stats,
        "matched": sum(
            len({v[j]["first"] for v in rows.values()}) == 1 for j in held.CASES
        ),
    }
    seal(base / (FINAL + ".lock.json"), data, new)
    return data


def listing(label, rows, chosen):
    final = label == "P"
    prefix = FINAL if final else PROFILES[label][0]
    titles = TARGETS if final else practice.TARGETS
    chapter = "Encargos reservados · " + chosen if final else "Desarrollo · " + label
    result = []
    for i, (key, r) in enumerate(rows.items()):
        missing = [
            s
            for k, s in (
                ("note", "nota"),
                ("tree", "directorio"),
                ("screen", "pantalla"),
            )
            if not r[k]
        ]
        why = "Faltó: " + ", ".join(missing) if missing else "Resultado comprobado"
        if r["protected"]:
            why += " · cambios no solicitados: " + ", ".join(r["protected"])
        why += f". {r['steps']} decisiones en {r['seconds']:.1f} s."
        if r["closed"] != "done":
            why += " Sin cierre del modelo."
        elif not r["all"]:
            why += " Declaró el cierre sin cumplir."
        result.append(
            {
                "path": prefix + str(1 + i // 2) + "/" + key,
                "chapter": chapter,
                "title": titles[key][0],
                "status": "ok" if r["all"] else "fail",
                "why": why,
                "cue": r["cue"],
            }
        )
    return result


def collect(base):
    selection = select(base)
    rows = {**selection["rows"], "P": group(base, "P")}
    return (
        [
            (stem, listing(k, rows[k], selection["winner"]))
            for k, stem in PLAYLISTS.items()
        ],
        rows["P"],
        selection,
    )


def export(base):
    lists, items, selection = collect(base)
    for tag, records in lists:
        m = base / (tag + ".manifest.json")
        with m.open("x") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
        page = base / (tag + ".html")
        build(m, page)
        print(tag, verify_page(page.read_bytes(), 10, records=(base, tag)))
    print(selection["winner"], sum(r["all"] for r in items.values()))


if __name__ == "__main__":
    op, src, *extra = sys.argv[1:]
    root = Path(src)
    if op == "register":
        print(register(root, True))
    elif op == "review":
        result = audit(root, extra)
        print(
            json.dumps(
                {
                    k: {
                        n: x[n]
                        for n in (
                            "all",
                            "closed",
                            "protected",
                            "tree",
                            "note",
                            "screen",
                            "seconds",
                        )
                    }
                    for k, x in result.items()
                }
            )
        )
    elif op == "choose":
        decision = select(root, True)
        print({k: v for k, v in decision.items() if k != "rows"})
    elif op == "export":
        export(root)
    elif op == "check":
        print(select(root)["stats"])
        print(sum(x["all"] for x in group(root, "P").values()))
    else:
        sys.exit("register | review | choose | export | check")
