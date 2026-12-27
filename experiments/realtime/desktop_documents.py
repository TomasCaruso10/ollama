"""Unseen apps. Static offline assets only; no contacts, live files, or tools."""

import hashlib
import io
import json
import socket
import sys
import time
import zipfile
from pathlib import Path

from desktop_audit import ensure
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

MODE = "journal2-anchor-minimal"
NAMES = {
    "ensayo": (
        ("Caliza", "Tilo", "Llama", "Agua", "Talud", "Lino"),
        ("carga", "pago", "saldo", "sello"),
        "Tilo",
        "saldo",
        731,
    ),
    "lago": (
        ("Lagos", "Greda", "Dunas", "Islas", "Lunas", "Monte"),
        ("remito", "recibo", "lista", "resumen"),
        "Lunas",
        "remito",
        531,
    ),
    "cerro": (
        ("Bahia", "Cielo", "Tierra", "Bosque", "Roca", "Claros"),
        ("tinta", "tinto", "cobre", "tabla"),
        "Cielo",
        "tinto",
        197,
    ),
    "oeste": (
        ("Roble", "Pino", "Pasto", "Flores", "Monte", "Ceibo"),
        ("orden", "cierre", "caja", "libro"),
        "Ceibo",
        "caja",
        473,
    ),
    "norte": (
        ("Ribera", "Viento", "Plaza", "Sauce", "Costa", "Palmas"),
        ("serie", "sello", "sobre", "clase"),
        "Plaza",
        "sobre",
        287,
    ),
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pdf(rows):
    import cairo

    stream = io.BytesIO()
    with cairo.PDFSurface(stream, 605, 405) as surface:
        surface.set_metadata(cairo.PDF_METADATA_CREATE_DATE, "2026-12-20T00:00:00Z")
        surface.set_metadata(cairo.PDF_METADATA_MOD_DATE, "2026-12-20T00:00:00Z")
        ctx = cairo.Context(surface)
        ctx.select_font_face(
            "DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD
        )
        for index, (title, code) in enumerate(rows, 1):
            ctx.set_source_rgb(0.98, 0.97, 0.92)
            ctx.paint()
            ctx.set_source_rgb(0.07, 0.22, 0.27)
            for x, y, n, label in (
                (38, 50, 15, "FICHA DE EXPEDICIÓN"),
                (524, 50, 15, f"{index} / 6"),
                (38, 165, 58, title),
                (39, 240, 19, "Número de envío"),
                (38, 310, 50, str(code)),
            ):
                ctx.set_font_size(n)
                ctx.move_to(x, y)
                ctx.show_text(label)
            ctx.show_page()
    return stream.getvalue()


def archive(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as bundle:
        for key, val in entries.items():
            bundle.writestr(zipfile.ZipInfo(key, (2026, 12, 20, 12, 0, 0)), val)
    return out.getvalue()


def packet(series):
    titles, entries, focus, member, n = NAMES[series]
    pages = [(title, str(10000 + n * 7 + i * 431)) for i, title in enumerate(titles)]
    children = {
        f"{x}.txt": f"Registro {x} / {n + i * 17}\n" for i, x in enumerate(entries)
    }
    return pages, children, focus, member + ".txt"


def tasks(series):
    pages, children, focus, filename = packet(series)
    pdf_task = (
        "booklet",
        {"Fichas.pdf": pdf(pages)},
        f"Dejá a la vista en el panel principal del PDF la ficha de {focus}, no solo en las miniaturas. El título y su número de envío tienen que quedar legibles juntos. No cierres la aplicación.",
    )
    zip_task = (
        "bundle",
        {"Lote.zip": archive(children), "guia.txt": "Original\n"},
        f"Extraé solo {filename} del ZIP en la misma carpeta que contiene Lote.zip, sin crear subcarpetas. Conservá el ZIP y los demás archivos.",
    )
    return (
        (pdf_task, zip_task)
        if series in ("ensayo", "lago", "oeste")
        else (zip_task, pdf_task)
    )


def design(series):
    return {
        "series": series,
        "mode": MODE,
        "binary": "realtime23",
        "budget": 12,
        "time": 220,
        "episodes": [
            {
                "app": app,
                "files": {
                    k: digest(v if isinstance(v, bytes) else v.encode())
                    for k, v in files.items()
                },
                "request": goal,
            }
            for app, files, goal in tasks(series)
        ],
    }


def signature():
    return digest(
        json.dumps(
            [design(s) for s in NAMES], sort_keys=True, ensure_ascii=False
        ).encode()
    )


def preview(folder):
    root = Path(folder)
    root.mkdir(mode=0o700)
    for app, files, _ in tasks("ensayo"):
        with guest(root / app, app, files) as sc:
            time.sleep(1.5)
            sc.image().save(root / (app + ".png"))
            print(app, flush=True)


def run(dest, host, peer, series):
    ensure(series != "ensayo", "not an evaluation deck")
    spec = design(series)
    path = Path(dest)
    path.mkdir(mode=0o700)
    (path / "design.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        conn, addr = listener.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(conn), path, 800, spec["budget"], watch=True)
            ready = lab.get("ready")
            ensure(
                ready["mode"] == MODE and ready["binary"] == spec["binary"],
                "wrong runtime",
            )
            (path / "backend.json").write_text(json.dumps(ready))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.timeout = spec["time"]
            for app, files, goal in tasks(series):
                lab.trial(app, app, files, goal)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "open stream")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(signature())
    else:
        {"preview": preview, "run": run}[sys.argv[1]](*sys.argv[2:])
