"""Precommit, score and compare two input histories. Never used by the actor."""

import json
import sys
from pathlib import Path

import desktop_recovery_confirmation as held
import desktop_recovery_portfolio as known
import desktop_recovery_portfolio_check as prior
from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_evidence import build
from desktop_metrics import audit_case
from desktop_recovery_box_check import track
from desktop_recovery_caution import trace
from desktop_recovery_portfolio_check import load, seal
from desktop_recovery_transfer import READY
from desktop_recovery_transfer_check import evidence, inputs
from desktop_recovery_view import checkpoint
from desktop_showcase import verify_page
from desktop_tandem_check import content, matches

CLIENTS = {
    "R": ("revPortfolio", prior.PROFILES["R"][1]),
    "T": (
        "revRecent",
        "e917816dd1758dcf867c302c9e7fbb8678acbc0a2a6ff6a8c2824be40df74f97",
    ),
    "U": (
        "revCompact",
        "5893de8a7aa4b296bb85c58ac2d338e5241c6b78f9aecc80fbd4f9542c1b93d9",
    ),
}
FINAL = "revConfirmation"
ROOT = "lastInput.lock.json"
ORDER = [(c, i) for i in range(1, 6) for c in ("TU" if i % 2 else "UT")]
PLAYERS = {"T": "Jarvis-Ultima", "U": "Jarvis-Compacto", "V": "Jarvis-Confirmacion"}
TARGETS = {
    "job01": ("Nombre en Turnos", "dulce52", "Turnos/dulce52.txt"),
    "job02": ("Neto de la planilla", "Neto 104", "A1=104"),
    "job03left": ("Cuenta del documento", "95", "62+33=95"),
    "job04": ("Traslado indicado", None, "-"),
    "job05": ("Diferencia guardada", "67", "126-59=67"),
    "job06": ("Renombrar acta", None, "-"),
    "job07": ("Valores en la columna", None, "A1=35,A2=72"),
    "job08right": ("Una carpeta con la suma", None, "28+69=97"),
    "job09": ("Dos nombres con coma", "isla.txt, polo.txt", "-"),
    "job10right": ("Importe en Giros", "Pago 62", "94-32=62"),
}
CHANGES = {
    "job04": {"Envio": {"lirio.txt": "Flor\n"}, "menta.txt": "Hoja\n"},
    "job06": {"pampa37.txt": "Acta\n", "otro.txt": "Control\n"},
    "job08right": {"control.txt": "Original\n", "97": {}},
}


def register(base, new=False):
    previous = base / "revPortfolio.lock.json"
    ensure(
        fingerprint(previous)
        == "05e1871405471c031430459029c76eeea5f622b383a3b780eef2928c88aada36"
        and load(previous)["winner"] == "R",
        "unexpected reference",
    )
    ensure(list(known.CASES) == list(held.CASES) == list(TARGETS), "different order")
    names = (
        "desktop_recovery_last_check.py",
        "desktop_recovery_confirmation.py",
        "desktop_recovery_portfolio.py",
        "desktop_recovery_portfolio_check.py",
        "desktop_recovery_recency.patch",
        "desktop_recovery_compact.patch",
        "desktop_recovery_receipt.patch",
        "desktop_recovery_transfer.py",
        "desktop_recovery_second.py",
        "desktop_reflect.py",
        "desktop_reactive.py",
        "desktop_contract.py",
        "desktop_run.py",
        "desktop_actions.py",
        "desktop_tandem.py",
        "ULTIMA_ENTRADA.md",
    )
    sources = {n: fingerprint(Path(__file__).with_name(n)) for n in names}
    ref = {
        f"revPortfolio{i}.scores.json": fingerprint(
            base / f"revPortfolio{i}.scores.json"
        )
        for i in range(1, 6)
    }
    if new:
        ensure(
            not any(
                (base / (k + str(i))).exists()
                for k in ("revRecent", "revCompact", FINAL)
                for i in range(1, 6)
            ),
            "already explored",
        )
        prior.group(base, "P")
    settings = {
        "clients": {k: list(v) for k, v in CLIENTS.items()},
        "sources": sources,
        "prior": ref,
        "practice": known.design(),
        "reserved": held.design(),
        "order": [list(x) for x in ORDER],
    }
    return seal(base / ROOT, settings, new)


def choose(rows):
    ensure(
        list(rows) == list(CLIENTS)
        and all(list(r) == list(TARGETS) for r in rows.values()),
        "incomplete designs",
    )
    scores = {}
    for k, grid in rows.items():
        scores[k] = {
            "protected": sum(bool(s["protected"]) for s in grid.values()),
            "complete": sum(s["all"] for s in grid.values()),
            "false": sum(not s["all"] and s["closed"] == "done" for s in grid.values()),
            "both": sum(s["all"] and s["closed"] == "done" for s in grid.values()),
        }

    def rank(k):
        s = scores[k]
        return (
            s["protected"],
            -s["complete"],
            s["false"],
            -s["both"],
            list(CLIENTS).index(k),
        )

    return min(CLIENTS, key=rank), scores


def plan(root):
    base, prefix, n = root.parent, root.name[:-1], root.name[-1]
    ensure(
        n in "12345" and prefix in ("revRecent", "revCompact", FINAL),
        "unknown comparison",
    )
    lock = register(base)
    group = "practice"
    if prefix == FINAL:
        q = base / (FINAL + ".lock.json")
        selected = load(q)
        winner, scores = choose(selected["rows"])
        ensure(
            selected["winner"] == winner
            and selected["scores"] == scores
            and selected["protocol"] == lock,
            "selection changed",
        )
        group, lock = "reserved", fingerprint(q)
    else:
        winner = next(k for k, v in CLIENTS.items() if v[0] == prefix)
    marker = {
        "source": CLIENTS[winner][1],
        "protocol": lock,
        "binary": READY["binary"],
        "tag": root.name,
    }
    spec = load(base / ROOT)[group][int(n) - 1]
    ensure(
        load(root.with_suffix(".client.json")) == marker
        and load(root / "design.json") == spec
        and load(root / "backend.json") == READY
        and inspect(root)["resets"] == 2,
        "layout or client differs",
    )
    return spec


def final_grade(home, key, reading, actions):
    ensure(home.is_dir() and not home.is_symlink(), "bad evaluation folder")
    _, tree, _, initial = held.CASES[key]
    _, text, screen = TARGETS[key]
    allowed = (initial,) if text is None else (text, text + "\n")
    note = content(home / "Referencia.txt") in tuple(s.encode() for s in allowed)
    visible = reading == screen
    if key == "job02":
        visible = (visible and "TYPE =13*8" in actions) or reading == "A1=104;=13*8"
    work = home / "work"
    whole = matches(work, CHANGES.get(key, tree))
    damaged = []
    if text is None and not note:
        damaged.append("Referencia.txt")
    excluded = {"job04": "lirio.txt", "job06": "acta.txt"}.get(key)
    for name, value in tree.items():
        if name == excluded:
            continue
        p = work / name
        if isinstance(value, dict):
            if p.is_symlink() or not p.is_dir():
                damaged.append(name)
            else:
                for child, raw in value.items():
                    if content(p / child) != raw.encode():
                        damaged.append(name + "/" + child)
        elif content(p) != value.encode():
            damaged.append(name)
    return {"note": note, "screen": visible, "tree": whole}, damaged


def audit(root, readings=()):
    spec = plan(root)
    out = root.with_suffix(".scores.json")
    photos = evidence(root)
    keys = [e[0] for e in spec["tasks"]]
    views = (
        dict(zip(keys, readings, strict=True)) if readings else load(out)["readings"]
    )
    ensure(
        len(keys) == 2 and list(views) == keys and set(photos) == set(keys),
        "wrong cases",
    )
    rows = {}
    for key, _, _, goal, _ in spec["tasks"]:
        folder = root / key
        events = list(
            map(json.loads, (folder / "events.jsonl").read_text().splitlines())
        )
        inputs(events, goal)
        stats = audit_case(folder)
        retired = {r["id"] for _, k, r in events if k == "revision"}
        _, turns = track(events)
        moves = [t["answer"] for t in turns if t["delivered"]]
        active = [
            t
            for t in turns
            if t["reason"] in ("stop", "length") and t["id"] not in retired
        ]
        ensure(
            0 < len(active) <= spec["budget"]
            and not stats["totals"]["after_cancel"]
            and not any(t["id"] in retired and t["delivered"] for t in turns),
            "bad trial",
        )
        view = views[key]
        ensure(
            isinstance(view, str) and 0 < len(view) <= 55 and view.isprintable(),
            "invalid reading",
        )
        home = folder / "home"
        if root.name.startswith(FINAL):
            verdict, damage = final_grade(home, key, view, moves)
        else:
            verdict = prior.grade(home, key, view, moves)
            damage = prior.damage(home, key, True)
        ok = all(verdict.values())
        ensure(not (ok and damage), "changed protected objects")
        _, _, reviewed, later = trace(events)
        rows[key] = {
            **verdict,
            "all": ok,
            "protected": damage,
            "closed": stats["closed"],
            "first": turns[0]["frame"],
            "steps": len(active),
            "actions": moves,
            "review": reviewed,
            "later": later,
            "seconds": stats["active_s"],
            "frames": stats["totals"]["sent"],
            "hash": stats["hash"],
            "cue": checkpoint(events),
        }
    seal(out, {"proof": photos, "reports": rows, "readings": views}, bool(readings))
    return rows


def group(base, k):
    prefix = FINAL if k == "V" else CLIENTS[k][0]
    rows = {}
    for i in range(1, 6):
        rows.update(audit(base / (prefix + str(i))))
    ensure(list(rows) == list(TARGETS), "incomplete series")
    return rows


def select(base, new=False):
    lock = register(base)
    if new:
        ensure(
            not any((base / (FINAL + str(i))).exists() for i in range(1, 6)),
            "already started",
        )
    rows = {"R": prior.group(base, "P"), "T": group(base, "T"), "U": group(base, "U")}
    winner, scores = choose(rows)
    matched = sum(len({r[key]["first"] for r in rows.values()}) == 1 for key in TARGETS)
    data = {
        "rows": rows,
        "scores": scores,
        "winner": winner,
        "protocol": lock,
        "matched": matched,
    }
    seal(base / (FINAL + ".lock.json"), data, new)
    return data


def collect(base):
    selection = select(base)
    actual = group(base, "V")
    pages = []
    for label, title in PLAYERS.items():
        last = label == "V"
        rows = actual if last else selection["rows"][label]
        prefix = FINAL if last else CLIENTS[label][0]
        chapter = (
            "Confirmación · " + selection["winner"] if last else "Historial · " + label
        )
        items = []
        for n, (key, r) in enumerate(rows.items()):
            missing = [
                v
                for k, v in (
                    ("note", "nota"),
                    ("tree", "carpeta"),
                    ("screen", "pantalla"),
                )
                if not r[k]
            ]
            why = "Faltó: " + ", ".join(missing) if missing else "Resultado comprobado"
            if r["protected"]:
                why += " · cambios ajenos al pedido: " + ", ".join(r["protected"])
            why += f". {r['steps']} decisiones en {r['seconds']:.1f} s."
            if r["closed"] != "done":
                why += " Sin cierre del modelo."
            elif not r["all"]:
                why += " Cerró sin cumplir."
            items.append(
                {
                    "path": prefix + str(1 + n // 2) + "/" + key,
                    "status": "ok" if r["all"] else "fail",
                    "why": why,
                    "chapter": chapter,
                    "title": (TARGETS if last else prior.TARGETS)[key][0],
                    "cue": r["cue"],
                }
            )
        pages.append((title, items))
    return pages, actual, selection


if __name__ == "__main__":
    op, src, *extra = sys.argv[1:]
    p = Path(src)
    if op == "register":
        print(register(p, True))
    elif op == "review":
        rows = audit(p, extra)
        print(
            json.dumps(
                {
                    k: {
                        n: r[n]
                        for n in (
                            "all",
                            "closed",
                            "note",
                            "screen",
                            "tree",
                            "protected",
                            "seconds",
                        )
                    }
                    for k, r in rows.items()
                }
            )
        )
    elif op == "choose":
        print({k: v for k, v in select(p, True).items() if k != "rows"})
    elif op in ("check", "export"):
        pages, final, selection = collect(p)
        if op == "export":
            for stem, records in pages:
                m = p / (stem + ".manifest.json")
                with m.open("x") as f:
                    json.dump(records, f, ensure_ascii=False, indent=2)
                dest = p / (stem + ".html")
                build(m, dest)
                print(stem, verify_page(dest.read_bytes(), 10, records=(p, stem)))
        print(selection["winner"], sum(r["all"] for r in final.values()))
    else:
        sys.exit("register | review | choose | check | export")
