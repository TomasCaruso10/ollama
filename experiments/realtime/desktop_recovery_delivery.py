"""Offline recovery evidence. No captures, live agents or network access."""

import base64
import html
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from desktop_audit import ensure
from desktop_highlights import cut
from desktop_recovery_box_check import collect as boxes
from desktop_recovery_box_check import encoded
from desktop_recovery_box_check import feature as box_demo
from desktop_recovery_caution import compare as caution
from desktop_recovery_check import audit
from desktop_recovery_compare import compare
from desktop_recovery_detour import FILE as DETOUR
from desktop_recovery_detour import build as detour
from desktop_recovery_diagnostic import FILE as DIAGNOSTIC
from desktop_recovery_diagnostic import build as classified
from desktop_recovery_family_check import manifest as families
from desktop_recovery_front import build as crossed
from desktop_recovery_interference import report as interference
from desktop_recovery_inventory import ORDERS, SCENE
from desktop_recovery_inventory import check as inventory_check
from desktop_recovery_inventory import prepare as inventory_origin
from desktop_recovery_last_check import collect as recency
from desktop_recovery_ledger import FILE, READINGS, ledger, readings
from desktop_recovery_portfolio_check import collect as portfolio
from desktop_recovery_search_check import STEM as SEARCH
from desktop_recovery_search_check import audit as names_check
from desktop_recovery_search_check import collect as diversions
from desktop_recovery_selection import selected as choice
from desktop_recovery_selection import validate_fresh
from desktop_recovery_title_check import collect as headings
from desktop_recovery_title_check import register as title_register
from desktop_recovery_transfer_check import listing
from desktop_recovery_variety_check import collect as variety
from desktop_recovery_verdict import build as closing
from desktop_recovery_view import selected
from desktop_showcase import SUMS, digest, sums, verify_page, zipped
from desktop_slip_view import verify_stimulus

INDEX = "Inicio.html"
REEL = "Jarvis-Recuperacion.webm"
UNCUT = "Jarvis-SinCortes.webm"
UNCUT_HASH = "3223f0bc0e83ac17fa7eb356f2a3d817f3aee879027a062d20ded61f1f673125"
MOVIE_HASH = "af524ed5e06cb1ad2230c49fa89058dbeab35ff014a09407cf25896c506182c5"


def rename_pair(base):
    root = base / "revSearch1"
    scores = names_check(root)
    images = {}
    for key, first, target, expected, signature in (
        (
            "nameA",
            9,
            "sur67.txt",
            False,
            "4ebfb592d8a89ef4534c69d0a2353a99e72dd930261c334ee36a2e78922edea6",
        ),
        (
            "nameB",
            27,
            "mar28.txt",
            True,
            "42d888653b01070a875a439f216116840cfa46b0392f0fff8924998403394168",
        ),
    ):
        path = root / key
        item = scores[key]
        events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
        turns = {p["id"]: p for _, k, p in events if k == "result"}
        sent = {p["id"] for _, k, p in events if k == "executed"}
        typing = "TYPE " + target
        actions = [typing, "KEY CTRL+A"]
        if expected:
            actions.extend([typing, "CLICK 405 300", "CLICK 404 301"])
        actions.append("KEY Enter")
        ids = range(first, first + len(actions))
        actual = target if expected else target + ".txt"
        folder = path / "home/work"
        ensure(
            item["all"] is expected
            and item["name"] == target
            and item["hash"] == signature
            and item["note"]
            and set(ids) <= sent
            and [turns[i]["text"] for i in ids] == actions
            and {p.name for p in folder.iterdir()} == {"guia.txt", actual}
            and (folder / actual).read_bytes() == b"Lote\n"
            and (folder / "guia.txt").read_bytes() == b"Manual\n",
            "different rename trace",
        )
        images["@" + key + "@"] = encoded(path, turns[first + 2]["sha"])
    return images


def title_images(base):
    ensure(
        title_register(base)
        == "0f24f2400b4ad64506d2eff8f30fb976f77dbc2785b85f75e3cb00dc5867b367",
        "different layout experiment",
    )
    record = json.loads((base / "revHeader.lock.json").read_text())["evidence"]
    result = {}
    for w in (800, 420):
        for state in ("modified", "saved"):
            name = f"{w}/{state}-view.png"
            raw = (base / "title-geometry" / name).read_bytes()
            ensure(digest(raw) == record[name], "different layout sample")
            result[f"@{state}{w}@"] = base64.b64encode(raw).decode()
    return result


def inventory_images(base):
    spec, _ = inventory_origin(base)
    trials = [inventory_check(base, order) for order in ORDERS]
    result = {}
    for column, h in zip("AB", spec["views"][-2:], strict=True):
        result["@List" + column + "@"] = encoded(base / SCENE, h)
        for order, replies in zip(ORDERS, trials, strict=True):
            reply = replies[column]
            result[f"@{column}in{order}@"] = html.escape(
                reply if reply is not None else "Límite de salida"
            )
    return result


def images(base):
    path = base / "revSlipA/briefleft"
    verify_stimulus(path, "94")
    events = [
        json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()
    ]
    responses = {p["id"]: p for _, k, p in events if k == "result"}
    sent = {p["id"] for _, k, p in events if k == "executed"}
    ensure(
        [responses[i]["text"] for i in range(10, 16)]
        == ["TYPE 94", "KEY CTRL+A", "TYPE 94", "DONE", "KEY CTRL+S", "DONE"]
        and {i for i in sent if 10 <= i <= 15} == {10, 11, 12, 14, 15}
        and (path / "home/Referencia.txt").read_text().strip() == "94",
        "different correction",
    )
    result = {}
    for i in (11, 13, 15):
        sha = responses[i]["sha"]
        src = (path / (sha + ".jpg")).read_bytes()
        ensure(digest(src) == sha, "different source image")
        result["@IMG" + str(i) + "@"] = base64.b64encode(src).decode()
    return result | rename_pair(base) | title_images(base) | inventory_images(base)


MARKS = (
    "REF",
    "MATCH",
    "MIX",
    "BRIEF",
    "DIRECT",
    "FRESH",
    "CAUTIOUS",
    "FOCUS",
    "NOVEL",
    "RECEIPT",
    "SPANISH",
    "PORTFOLIO",
    "RECENT",
    "COMPACT",
    "CONFIRMED",
    "COVERED",
    "SHOWN",
    "ZF",
    "CF",
    "SF",
    "ZJ",
    "CJ",
    "SJ",
)


def labels(counts, pick):
    ensure(
        set(counts) == set(MARKS) and pick in ("F", "G", "H", "—"), "incomplete index"
    )
    for key, count in counts.items():
        bound = 9 if key in ("REF", "MATCH") else 10
        ensure(
            (pick == "—" and count == "—")
            or (pick != "—" and type(count) is int and 0 <= count <= bound),
            "invalid count",
        )
    if pick != "—":
        for x in "FJ":
            ensure(counts["C" + x] <= counts["S" + x], "unseen correction")
    return {f"@{k}@": str(v) for k, v in counts.items()} | {"@PICK@": pick}


def home(base, counts, pick, chosen="—", last="—", confirm="—"):
    ensure(
        (pick == "—" and confirm == "—")
        or (pick != "—" and confirm in ("R", "T", "U")),
        "bad confirmation",
    )
    ensure(
        (pick == "—" and last == "—") or (pick != "—" and last in ("L", "R", "S")),
        "unexpected final profile",
    )
    ensure(
        (chosen == "—" and pick == "—") or (pick != "—" and chosen in ("H", "K", "L")),
        "novel client",
    )
    page = Path(__file__).with_name("desktop_recovery_home.html").read_text()
    params = (
        images(base)
        | labels(counts, pick)
        | {"@CHOSEN@": chosen, "@LAST@": last, "@FINAL@": confirm}
    )
    for src, value in params.items():
        ensure(page.count(src) == 1, "missing marker: " + src)
        page = page.replace(src, value)
    return page.encode()


def video(base):
    path = base / REEL
    raw = path.read_bytes()
    index = json.loads(path.with_suffix(".cuts.json").read_text())
    ensure(index["sha256"] == digest(raw) == MOVIE_HASH, "changed video")
    playlist = json.loads(path.with_suffix(".playlist.json").read_text())
    ensure(len(playlist) == len(index["takes"]) == 10, "wrong clip count")
    for i, (src, t, op, *_) in enumerate(playlist):
        ensure((base / src).resolve().is_relative_to(base.resolve()), "invalid scene")
        sequence = index["takes"][str(i)]
        signature, samples = cut(base / src, t, op)
        ensure(
            signature == sequence["events"]
            and src == sequence["path"]
            and len(samples) == 60
            and json.loads(json.dumps(samples)) == sequence["samples"],
            "changed video provenance",
        )
    return raw


def page(base, name, expected):
    records = json.loads((base / (name + ".manifest.json")).read_text())
    ensure(records == expected, "metadata or grade changed: " + name)
    raw = (base / (name + ".html")).read_bytes()
    print(name, verify_page(raw, len(records), records=(base, name)))
    return raw


def slips(base):
    entries = json.loads((base / "Jarvis-Cero.manifest.json").read_text())
    paths = (
        "revSlipA/briefleft",
        "revSlipA/briefright",
        "revSlipB/briefleft",
        "revSlipB/briefright",
    )
    ensure([row["path"] for row in entries] == list(paths), "wrong disturbance trials")
    for idx, (tag, value) in enumerate(
        zip(paths, ("94", "49", "48", "83"), strict=True)
    ):
        folder = base / tag
        side = folder.name.removeprefix("brief")
        item = audit(folder.parent)["items"][side]
        step, _ = verify_stimulus(folder, value)
        saved = (folder / "home/Referencia.txt").read_text().strip()
        ensure(
            item["all"] == (idx % 2 == 0)
            and saved == (value if item["all"] else value + "0")
            and entries[idx]["status"] == ("ok" if item["all"] else "fail")
            and entries[idx]["cue"][:2] == ["ask", step]
            and ("En disco quedó " + saved + ".") in entries[idx]["why"],
            "bad disturbance grade",
        )
    return entries


def gather(base):
    refs, summary = compare(base)
    held = list(selected(base, "hold"))
    scenes, hidden, _ = boxes(base)
    ensure(
        summary["proof"]["all"] == summary["proof"]["n"] == len(refs) == 9
        and len(held) == 10
        and all(e["status"] == "ok" for e in held)
        and summary == json.loads((base / "comparison.json").read_text()),
        "different outcomes",
    )
    extra = list(listing(base))
    decision = choice(base)
    brief, g = families(base, "revBrief")
    direct, h = families(base, "revDirect")
    fresh, n = validate_fresh(base)
    careful, changes = caution(base, n)
    focus, lf = families(base, "revFocus")
    novel, tasks, choice_record = variety(base)
    ensure(choice_record["stats"]["L"]["all"] == lf["all"], "different L")
    probes, stats, pairs = interference(base)
    ensure(
        {"stats": stats, "pairs": pairs}
        == json.loads((base / "interference.json").read_text()),
        "different perturbation scores",
    )
    new_sets, final_tasks, registration = portfolio(base)
    layout, title_counts = headings(base)
    more, reserved, latest = recency(base)
    ensure(
        latest["scores"]["R"]["complete"]
        == sum(r["all"] for r in final_tasks.values()),
        "changed R",
    )
    ensure(
        registration["stats"]["L"]["all"] == sum(row["all"] for row in tasks.values()),
        "changed development reference",
    )
    scores = {
        "RECENT": latest["scores"]["T"]["complete"],
        "COMPACT": latest["scores"]["U"]["complete"],
        "CONFIRMED": sum(r["all"] for r in reserved.values()),
        "RECEIPT": registration["stats"]["R"]["all"],
        "COVERED": title_counts["covered"]["all"],
        "SHOWN": title_counts["shown"]["all"],
        "SPANISH": registration["stats"]["S"]["all"],
        "PORTFOLIO": sum(row["all"] for row in final_tasks.values()),
        "REF": summary["control"]["all"],
        "MATCH": summary["same_initial"],
        "MIX": sum(e["status"] == "ok" for e in extra),
        "BRIEF": g["all"],
        "DIRECT": h["all"],
        "FRESH": n["all"],
        "FOCUS": lf["all"],
        "NOVEL": sum(task["all"] for task in tasks.values()),
        "CAUTIOUS": sum(z["K"]["success"] for z in changes.values()),
    }
    for k in "FJ":
        scores["Z" + k] = stats[k]["all"]
        scores["C" + k] = stats[k]["corrected"]
        scores["S" + k] = stats[k]["seen"]
    items = {
        INDEX: home(
            base,
            scores,
            decision["winner"],
            choice_record["winner"],
            registration["winner"],
            latest["winner"],
        ),
        REEL: video(base),
    }
    original = (base / UNCUT).read_bytes()
    ensure(digest(original) == UNCUT_HASH, "different uncut footage")
    items[UNCUT] = original
    search, _ = diversions(base)
    playlists = (
        ("Jarvis-Diez", held),
        ("Jarvis-Revision", list(selected(base, "control"))),
        ("Jarvis-Cero", slips(base)),
        ("Jarvis-Referencia", refs),
        ("Jarvis-Transferencia", extra),
        ("Jarvis-Lectura", brief),
        ("Jarvis-Directa", direct),
        ("Jarvis-Nuevas", fresh),
        ("Jarvis-Cautela", careful),
        ("Jarvis-Foco", focus),
        ("Jarvis-Variedad", novel),
        ("Jarvis-CeroF", probes["F"]),
        ("Jarvis-CeroJ", probes["J"]),
        ("Jarvis-Ocultos", hidden),
        (SEARCH, search),
        *new_sets,
        *layout,
        *more,
    )
    for name, rows in playlists:
        items[name + ".html"] = page(base, name, rows)
    items[FILE] = ledger(base, playlists)
    items[READINGS] = readings(base)
    with tempfile.TemporaryDirectory() as folder:
        dst = Path(folder) / "Jarvis-Cruce.html"
        crossed(base, dst)
        ensure((base / dst.name).read_bytes() == dst.read_bytes(), "changed crossover")
        items[dst.name] = dst.read_bytes()
        dst = Path(folder) / "Jarvis-Cierre.html"
        closing(base, dst)
        ensure(
            (base / dst.name).read_bytes() == dst.read_bytes(), "changed review images"
        )
        items[dst.name] = dst.read_bytes()
        dst = Path(folder) / "Jarvis-Caja.html"
        box_demo(scenes, dst)
        ensure((base / dst.name).read_bytes() == dst.read_bytes(), "changed Caja demo")
        items[dst.name] = dst.read_bytes()
    diagnosis, _ = classified(base)
    ensure((base / DIAGNOSTIC).read_bytes() == diagnosis, "changed diagnostic")
    items[DIAGNOSTIC] = diagnosis
    items[DETOUR] = detour(base)
    ensure(
        (base / DETOUR).read_bytes() == items[DETOUR], "changed spontaneous recovery"
    )
    items["Informe-Jarvis.md"] = b"\n\n".join(
        Path(__file__).with_name(n).read_bytes()
        for n in (
            "RESULTADOS_RECUPERACION.md",
            "RECUPERACION.md",
            "TRANSFERENCIA_RECUPERACION.md",
            "BALANCE_RECUPERACION.md",
            "SELECCION_RECUPERACION.md",
            "SEGUNDA_SERIE.md",
            "INTERFERENCIA_RECUPERACION.md",
            "CAJA_RECUPERACION.md",
            "CAUTELA_RECUPERACION.md",
            "VARIEDAD_RECUPERACION.md",
            "VERIFICADOR_RECUPERACION.md",
            "BUSQUEDA_RECUPERACION.md",
            "VENTANA_RECUPERACION.md",
            "HISTORIAL_RECUPERACION.md",
            "TITULO_RECUPERACION.md",
            "INVENTARIO_RECUPERACION.md",
            "ULTIMA_ENTRADA.md",
            "REPETIR_RECUPERACION.md",
        )
    )
    return items


def inspect(data, items):
    with zipfile.ZipFile(io.BytesIO(data)) as f:
        ensure(
            sorted(f.namelist()) == sorted([*items, SUMS]) and f.testzip() is None,
            "missing or duplicate member",
        )
        for k, v in items.items():
            ensure(
                f.getinfo(k).file_size == len(v) and f.read(k) == v,
                "changed member " + k,
            )
        ensure(f.read(SUMS) == sums(items), "bad checksums")
        links = re.findall('href="([^"]+)"', f.read(INDEX).decode())
        ensure(
            sorted(links) == sorted(set(items) - {INDEX} | {SUMS}), "incomplete index"
        )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    target = root / "Jarvis-Recuperacion.zip"
    if sys.argv[2:] == ["preview"]:
        (root / "preview.html").write_bytes(home(root, dict.fromkeys(MARKS, "—"), "—"))
    else:
        kit = gather(root)
        if sys.argv[2:] == ["build"]:
            archive = zipped(kit)
            inspect(archive, kit)
            with target.open("xb") as stream:
                stream.write(archive)
        data = target.read_bytes()
        inspect(data, kit)
        print(len(data), digest(data))
