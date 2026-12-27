"""One row per verified viewer episode. Separate experimental sets; no grand rate."""

import csv
import io
import json
import re

from desktop_audit import ensure
from desktop_metrics import audit_case

FILE = "Resultados.csv"
COLUMNS = (
    "visor",
    "episodio",
    "registro",
    "caso",
    "completo",
    "cierre",
    "verificacion_pedida",
    "acciones_despues_verificacion",
    "acciones_fisicas",
    "segundos_activos",
    "consultas",
    "capturas",
    "cuadros_confirmados",
    "cuadros_usados",
    "retiros_visuales",
    "inicios_tras_retiro",
    "observacion",
    "sha256_eventos",
)


def label(text):
    ensure(
        isinstance(text, str)
        and bool(text.strip())
        and text.lstrip()[0] not in "=+-@"
        and all(c.isprintable() for c in text),
        "unsafe spreadsheet cell",
    )
    return text


def counts(events):
    requested = False
    after = total = 0
    for _, k, v in events:
        if k == "reconsider" and v["review"][0] == "verify":
            ensure(not requested, "duplicate verification")
            requested = True
        if k == "executed" and v["physical_events"] > 0:
            after += int(requested)
            total += 1
    return int(requested), after if requested else "", total


def ledger(base, playlists):
    stream = io.StringIO(newline="")
    w = csv.writer(stream, delimiter=";")
    w.writerow(COLUMNS)
    used = set()
    for group, items in playlists:
        ensure(
            re.fullmatch("Jarvis-[A-Za-z]+", group) and items,
            "empty or unexpected playlist",
        )
        for order, row in enumerate(items, 1):
            tag = row["path"]
            ensure(
                re.fullmatch("rev[A-Za-z0-9]+/[A-Za-z0-9]+", tag) and tag not in used,
                "duplicate or bad path",
            )
            used.add(tag)
            path = base / tag
            ensure(
                path.resolve().is_relative_to(base.resolve())
                and row["status"] in ("ok", "fail"),
                "bad episode",
            )
            stats = audit_case(path)
            t = stats["totals"]
            ensure(
                t["after_cancel"] == 0 and t["sent"] == t["ack"], "unverified control"
            )
            with (path / "events.jsonl").open() as f:
                review, later, moves = counts(map(json.loads, f))
            cells = [
                group + ".html",
                order,
                tag,
                label(row["title"]),
                int(row["status"] == "ok"),
                label(stats["closed"]),
                review,
                later,
                moves,
                format(stats["active_s"], ".4f").replace(".", ","),
                t["queries"],
                t["camera"],
                t["ack"],
                t["referenced"],
                t["visual_revisions"],
                t["after_cancel"],
                label(row["why"]),
                stats["hash"],
            ]
            ensure(len(cells) == len(COLUMNS), "ledger mismatch")
            w.writerow(cells)
    ensure(used, "no episodes")
    return stream.getvalue().encode("utf-8-sig")


READINGS = "Lecturas.csv"


def comparison(rows, answers):
    from desktop_recovery_diagnostic import DIRECTED, summary

    order = ("N", "O", "A", "B", "C")
    ensure(set(answers) == set(order), "missing comparison")
    expected = {(name, mark) for name, marks in answers["N"].items() for mark in marks}
    ensure(
        len(expected) == 32
        and len(rows) == 32
        and {(r[0], r[1]) for r in rows} == expected,
        "unmatched observations",
    )
    for table in answers.values():
        summary(table)
        ensure(
            {(k, s) for k, subset in table.items() for s in subset} == expected,
            "unmatched labels",
        )
    stream = io.StringIO(newline="")
    w = csv.writer(stream, delimiter=";")
    w.writerow(
        [
            "serie",
            "caso",
            "esperado",
            "N_minimo",
            "O_directo",
            "A_actual",
            "B_inicial_actual",
            "C_actual_actual",
            "sha256_inicial_B",
            "sha256_actual",
        ]
    )
    for k, state, _, initial, current, _ in rows:
        ensure(
            initial != current
            and all(re.fullmatch("[0-9a-f]{64}", v) for v in (initial, current)),
            "bad image hashes",
        )
        w.writerow(
            [
                "dirigido" if k in DIRECTED else "ficha",
                label(k),
                label(state),
                *[label(answers[mode][k][state]) for mode in order],
                initial,
                current,
            ]
        )
    return stream.getvalue().encode("utf-8-sig")


def readings(base):
    from desktop_recovery_multiview import prepare, totals
    from desktop_recovery_readonly import check

    _, windows = totals(base)
    results = {k: check(base, k)[0] for k in "NO"}
    return comparison(prepare(base)[0], results | windows)
