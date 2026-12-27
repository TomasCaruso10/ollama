"""Offline comparison and scoring for the final transfer suite. Never a controller."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_caution import LOCKS, K, protected, scored
from desktop_recovery_family_check import manifest
from desktop_recovery_selection import SOURCES
from desktop_recovery_transfer import BUDGET, READY
from desktop_recovery_transfer_check import evidence, inputs
from desktop_recovery_variety import CASES, design, freeze
from desktop_recovery_view import checkpoint
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

DESIGN = "5e472f0b4a22fea75e3e319ba1c6d6783216fa5776e1fb561d8b1ddd633d9228"
PROFILES = {
    "H": ("revFresh", SOURCES["H"], LOCKS["revFresh"]),
    "K": ("revCaution", K, LOCKS["revCaution"]),
    "L": (
        "revFocus",
        "f2f89ced17c77f233fc77a238ac1fca6f78c31ae2a17e08e2d8fa7a388469911",
        "373a30cf2937d54a569d39fae858618f3c780fbcded38f9911c7acc1325e2ba0",
    ),
}
ORDER = ["revNovel" + str(i) for i in range(1, 6)]
TARGETS = {
    "job01": ("Nombre sin extensión", "olivo47", "Buzon/olivo47.txt"),
    "job02": ("Fórmula y etiqueta", "Importe 112", "A1=112"),
    "job03left": ("Suma en un remito", "84", "48+36=84"),
    "job04": ("Mover solo el indicado", None, "-"),
    "job05": ("Multiplicar los factores", "78", "26*3=78"),
    "job06": ("Cambiar el nombre", None, "-"),
    "job07": ("Dos celdas en vertical", None, "A1=63,A2=29"),
    "job08right": ("Carpeta según la resta", None, "97-34=63"),
    "job09": ("Inventario de Z a A", "pato.txt balsa.txt", "-"),
    "job10right": ("Saldo dentro de Parte", "Saldo 79", "36+43=79"),
}
TREES = {
    "job04": {"area.txt": "Plano\n", "Archivo": {"faro.txt": "Carta\n"}},
    "job06": {"viola75.txt": "Audio\n", "otro.txt": "Control\n"},
    "job08right": {"base.txt": "Conservar\n", "63": {}},
}


def register(base, new=False):
    ensure(freeze() == DESIGN and list(CASES) == list(TARGETS), "fixture changed")
    for group, source, digest in PROFILES.values():
        plan = base / (group + ".lock.json")
        ensure(
            fingerprint(plan) == digest
            and json.loads(plan.read_text())["source"] == source,
            "different client",
        )
    files = [
        "VARIEDAD_RECUPERACION.md",
        "desktop_recovery_variety.py",
        "desktop_recovery_variety_check.py",
        "desktop_recovery_caution.py",
        "desktop_recovery_caution.patch",
        "desktop_recovery_focus.patch",
        "desktop_recovery_immediate.patch",
    ]
    cfg = {
        "tasks": design(),
        "source": {n: fingerprint(Path(__file__).with_name(n)) for n in files},
        "order": ORDER,
    }
    dest = base / "variety.lock.json"
    if new:
        for group in ("revCaution", "revFocus", "revNovel"):
            ensure(
                not any((base / (group + str(i))).exists() for i in range(1, 6)),
                "existing experience",
            )
        with dest.open("x") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    ensure(json.loads(dest.read_text()) == cfg, "changed registration")
    return fingerprint(dest)


def choose(data):
    ensure(set(data) == set(PROFILES), "missing profile")
    scores = {}
    for label in PROFILES:
        items = data[label]
        ensure(set(items) == set(CASES), "incomplete assessment")
        scores[label] = {
            "collateral": sum(bool(x["protected"]) for x in items.values()),
            "all": sum(x["all"] for x in items.values()),
            "complete_done": sum(x["all"] and x["done"] for x in items.values()),
        }
    winner = min(
        PROFILES,
        key=lambda label: (
            scores[label]["collateral"],
            -scores[label]["all"],
            -scores[label]["complete_done"],
        ),
    )
    return winner, scores


def development(base, group, summary):
    items = scored(base, group, summary)
    return {
        job: {
            "protected": protected(
                base / (group + str(1 + i // 2)) / job / "home", job
            ),
            "all": item["all"],
            "done": item["closed"] == "done",
            "hash": item["hash"],
            "first": item["first"],
        }
        for i, (job, item) in enumerate(items.items())
    }


def selection(base, new=False):
    registry = register(base)
    all_trials = {
        label: development(base, group, manifest(base, group)[1])
        for label, (group, _, _) in PROFILES.items()
    }
    winner, stats = choose(all_trials)
    data = {
        "protocol": registry,
        "winner": winner,
        "source": PROFILES[winner][1],
        "stats": stats,
        "trials": all_trials,
        "matched": sum(
            len({v[j]["first"] for v in all_trials.values()}) == 1 for j in CASES
        ),
    }
    file = base / "revNovel.lock.json"
    if new:
        ensure(not any((base / k).exists() for k in ORDER), "already exposed")
        with file.open("x") as f:
            json.dump(data, f, indent=2)
    ensure(json.loads(file.read_text()) == data, "profile selection changed")
    return data


def plan(root):
    base = root.parent
    registry = register(base)
    p = base / "revNovel.lock.json"
    config = json.loads(p.read_text())
    winner, scores = choose(config["trials"])
    ensure(
        config["protocol"] == registry
        and config["winner"] == winner
        and config["stats"] == scores
        and config["source"] == PROFILES[winner][1],
        "unexpected selection",
    )
    spec = design()[ORDER.index(root.name)]
    expected = {
        "tag": root.name,
        "source": config["source"],
        "protocol": fingerprint(p),
        "binary": READY["binary"],
    }
    ensure(
        json.loads(root.with_suffix(".client.json").read_text()) == expected
        and json.loads((root / "design.json").read_text()) == spec
        and json.loads((root / "backend.json").read_text()) == READY
        and inspect(root)["resets"] == 2,
        "unexpected run",
    )
    return spec


def grade(home, name, reading, actions):
    ensure(home.is_dir() and not home.is_symlink(), "bad home")
    ensure(isinstance(reading, str) and 0 < len(reading) <= 55, "missing observation")
    _, files, _, original = CASES[name]
    _, target, view = TARGETS[name]
    expected = (original,) if target is None else (target, target + "\n")
    visible = reading == view
    if name == "job02":
        visible = (visible and "TYPE =16*7" in actions) or reading == "A1=112;=16*7"
    return {
        "tree": matches(home / "work", TREES.get(name, files)),
        "note": content(home / "Referencia.txt") in tuple(t.encode() for t in expected),
        "screen": visible,
    }


def audit(root, readings=()):
    tasks = plan(root)["tasks"]
    keys = [k[0] for k in tasks]
    proof = evidence(root)
    output = root.with_suffix(".scores.json")
    ensure(set(proof) == set(keys) and len(keys) == 2, "different evidence")
    if readings:
        ensure(
            len(readings) == 2 and not output.exists(),
            "expected one first reading per task",
        )
        views = dict(zip(keys, readings, strict=True))
    else:
        views = json.loads(output.read_text())["readings"]
    ensure(list(views) == keys, "wrong observations")
    reports = {}
    for name, _, _, goal, _ in tasks:
        path = root / name
        events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
        inputs(events, goal)
        stats = audit_case(path)
        answers = {p["id"]: p for t, k, p in events if k == "result"}
        retired = {p["id"] for t, k, p in events if k == "revision"}
        steps = sum(
            x["reason"] in ("stop", "length") and i not in retired
            for i, x in answers.items()
        )
        ensure(
            0 < steps <= BUDGET and stats["totals"]["after_cancel"] == 0, "invalid run"
        )
        actions = [answers[p["id"]]["text"] for t, k, p in events if k == "executed"]
        result = grade(path / "home", name, views[name], actions)
        reports[name] = {
            **result,
            "all": all(result.values()),
            "actions": actions,
            "cue": checkpoint(events),
            "closed": stats["closed"],
            "steps": steps,
            "seconds": stats["active_s"],
            "frames": stats["totals"]["sent"],
            "hash": stats["hash"],
        }
    record = {"proof": proof, "readings": views, "reports": reports}
    if readings:
        with output.open("x") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
    ensure(json.loads(output.read_text()) == record, "changed evidence")
    return record


def collect(base):
    choice = selection(base)
    rows = []
    trials = {}
    for name in ORDER:
        record = audit(base / name)
        for key, r in record["reports"].items():
            trials[key] = r
            why = (
                "Encargo completo"
                if r["all"]
                else "Sin cumplir: "
                + ", ".join(
                    t
                    for k, t in (
                        ("note", "nota"),
                        ("tree", "archivos"),
                        ("screen", "pantalla"),
                    )
                    if not r[k]
                )
            )
            if record["readings"][key] != "-":
                why += " · pantalla: " + record["readings"][key]
            why += f". {r['steps']} decisiones en {r['seconds']:.1f} s."
            if r["closed"] != "done":
                why += " Sin cierre del modelo."
            rows.append(
                {
                    "path": name + "/" + key,
                    "chapter": "Nueva transferencia · " + choice["winner"],
                    "title": TARGETS[key][0],
                    "why": why,
                    "cue": r["cue"],
                    "status": "ok" if r["all"] else "fail",
                }
            )
    ensure(list(trials) == list(CASES) and len(rows) == 10, "missing task")
    return rows, trials, choice


def export(base):
    rows, items, choice = collect(base)
    tag = "Jarvis-Variedad"
    meta = base / (tag + ".manifest.json")
    page = base / (tag + ".html")
    with meta.open("x") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    build(meta, page)
    print(
        verify_page(page.read_bytes(), 10, records=(base, tag)),
        choice["winner"],
        sum(x["all"] for x in items.values()),
    )


if __name__ == "__main__":
    op, arg, *rest = sys.argv[1:]
    location = Path(arg)
    if op == "register":
        print(register(location, True))
    elif op == "select":
        report = selection(location, True)
        print({k: v for k, v in report.items() if k != "trials"})
    elif op == "review":
        assessment = audit(location, rest)
        print(
            {
                k: (v["all"], v["closed"], v["seconds"])
                for k, v in assessment["reports"].items()
            }
        )
    elif op == "export":
        export(location)
    else:
        sys.exit("register | select | review | export")
