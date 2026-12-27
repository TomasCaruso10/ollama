"""Read-only GTK viewer and terminal summary for native Terra sessions."""

import argparse
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from desktop_observer import ROOT, picture, rows, sessions

LABELS = {
    "ask": "Observación",
    "prompt": "Instrucciones al motor",
    "result": "Respuesta de Terra",
    "sent": "Enviado a GNOME",
    "wait": "Espera",
    "done": "Terra indicó DONE",
    "error": "Error de entrada",
    "cancel": "Cancelación",
    "discard": "Descartada",
    "interrupted": "Interrumpida",
    "pause": "Pausa",
    "begin": "Inicio del gesto",
    "after": "Cuadro posterior",
    "first": "Primer fragmento",
    "cancel_ack": "Retiro recibido",
    "missing_after": "Sesión cerrada antes del cuadro posterior",
    "speech": "Voz detectada",
    "final": "Transcripción",
    "order": "Orden",
    "ready": "Escuchando",
    "closed": "Cierre",
    "bridge_failure": "Fallo del puente",
    "start": "Inicio",
    "connected": "Conexión",
    "limit": "Límite de registro",
}


def group(records):
    tickets = {0: []}
    for r in records:
        tickets.setdefault(r["id"], []).append(r)
    return tickets


def summary(records):
    cost = 0
    receipts = 0
    for r in records:
        cost += r.get("nominal_usd", 0)
        receipts += int("nominal_usd" in r)
    n = sum(r["event"] == "ask" for r in records)
    state = "Cerrada" if any(r["event"] == "closed" for r in records) else "Sin cierre"
    if any(r["event"] == "limit" for r in records):
        state = "Registro lleno"
    return f"{state}   ·   {n} consultas   ·   {receipts} con uso informado   ·   USD {cost:.6f} estimados"


def caption(ticket, items):
    if not ticket:
        return "Sesión · voz y estado"
    by = {r["event"]: r for r in items}
    result = by.get("result", {})
    action = result.get("text") or result.get("reason") or "…"
    outcome = next(
        (
            k
            for k in (
                "cancel",
                "discard",
                "pause",
                "interrupted",
                "error",
                "done",
                "sent",
                "wait",
                "begin",
                "result",
            )
            if k in by
        ),
        "ask",
    )
    repeats = by.get(outcome, {}).get("repeats", 0)
    repeated = f"  ×{repeats}" if repeats >= 3 else ""
    if by.get("after", {}).get("changed") is False:
        repeated += " · sin cambio apreciable"
    elapsed = result.get("elapsed")
    duration = f"   {elapsed:.2f} s" if elapsed is not None else ""
    return f"#{ticket}   {action}{repeated}   ·   {LABELS[outcome]}{duration}"


def details(items):
    out = []
    for r in sorted(items, key=lambda r: r["event"] == "prompt"):
        out.append(r.get("at", "")[11:23] + "   " + LABELS.get(r["event"], r["event"]))
        for k, v in r.items():
            if k not in ("at", "event", "id", "ms", "image") and v is not None:
                out.append(
                    f"   {k}: "
                    + (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                )
        out.append("")
    return "\n".join(out)


def render(folder, row, gesture):
    from PIL import Image, ImageDraw

    im = Image.open(io.BytesIO(picture(folder, row["image"]))).convert("RGB")
    parts = gesture.split()
    if (
        parts
        and parts[0].upper() in ("CLICK", "DOUBLE", "RIGHT", "MOVE", "DRAG")
        and len(parts) in (3, 5)
        and all(s.isdecimal() and len(s) <= 4 for s in parts[1:])
    ):
        xy = list(map(int, parts[1:]))
        pen = ImageDraw.Draw(im)
        if len(xy) == 4:
            pen.line(xy, fill="#ff2966", width=3)
        for x, y in zip(xy[::2], xy[1::2]):
            for radius, color in ((13, "white"), (11, "#f9004b")):
                pen.ellipse(
                    (x - radius, y - radius, x + radius, y + radius),
                    outline=color,
                    width=2,
                )
    return im


def window(root=ROOT):
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib, Gtk

    win = Gtk.Window(title="Terra · Observador local")
    win.set_default_size(1320, 900)
    win.set_focus_on_map(False)
    win.set_border_width(12)

    def box(parent, vertical=False, expand=False):
        b = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL
            if vertical
            else Gtk.Orientation.HORIZONTAL,
            spacing=8,
        )
        parent.pack_start(b, expand, expand, 0)
        return b

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    win.add(body)
    bar = box(body)
    follow = Gtk.CheckButton(label="Seguir en vivo")
    follow.set_active(True)
    bar.add(follow)
    select = Gtk.ComboBoxText()
    bar.add(select)
    status = Gtk.Label(xalign=0)
    bar.add(status)
    goal = Gtk.Label(xalign=0, selectable=True)
    goal.set_ellipsize(3)
    body.add(goal)
    decision = Gtk.Label(xalign=0, selectable=True)
    decision.set_ellipsize(3)
    body.add(decision)
    compare = box(body)
    images = []
    for name in (
        "Lo que vio Terra · objetivo marcado",
        "Después del gesto / cambio detectado",
    ):
        col = box(compare, True, True)
        col.add(Gtk.Label(label=name))
        image = Gtk.Image()
        image.set_size_request(480, 360)
        col.add(image)
        images.append(image)
    bottom = box(body, expand=True)
    store = Gtk.ListStore(int, str)
    table = Gtk.TreeView(model=store)
    cell = Gtk.CellRendererText(ellipsize=3)
    table.append_column(Gtk.TreeViewColumn("Decisión y estado", cell, text=1))
    info = Gtk.TextView(
        editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR
    )
    for widget in (table, info):
        sc = Gtk.ScrolledWindow()
        sc.set_min_content_height(145)
        sc.add(widget)
        bottom.pack_start(sc, True, True, 0)
    state = {
        "paths": [],
        "folder": None,
        "tickets": {},
        "stamp": None,
        "changing": False,
    }

    def view(*_):
        model, it = table.get_selection().get_selected()
        if it is None:
            return
        items = state["tickets"].get(model[it][0], [])
        by = {r["event"]: r for r in items}
        goal.set_text("Orden: " + by.get("ask", {}).get("goal", "—"))
        decision.set_text(caption(model[it][0], items))
        info.get_buffer().set_text(details(items))
        for image, row, action in zip(
            images,
            [by.get("ask"), by.get("after") or by.get("discard")],
            [by.get("result", {}).get("text") or "", ""],
        ):
            image.clear()
            if not row or not row.get("image"):
                continue
            try:
                im = render(state["folder"], row, action)
                im.thumbnail(
                    (
                        min(800, max(480, (win.get_size()[0] - 50) // 2)),
                        max(360, win.get_size()[1] - 360),
                    )
                )
                buf = GdkPixbuf.Pixbuf.new_from_bytes(
                    GLib.Bytes.new(im.tobytes()),
                    GdkPixbuf.Colorspace.RGB,
                    False,
                    8,
                    *im.size,
                    im.width * 3,
                )
                image.set_from_pixbuf(buf)
            except (OSError, ValueError):
                status.set_text("Imagen ausente o modificada")

    def refresh(*_):
        if state["changing"]:
            return True
        state["changing"] = True
        try:
            paths = sessions(root)
            name = select.get_active_text()
            if paths != state["paths"]:
                state["paths"] = paths
                select.remove_all()
                for p in paths:
                    select.append_text(p.name)
                select.set_active(
                    next((i for i, p in enumerate(paths) if p.name == name), 0)
                )
            if not paths:
                status.set_text("Esperando una sesión de Ctrl+Shift+F12")
                if state["folder"]:
                    store.clear()
                    for image in images:
                        image.clear()
                    info.get_buffer().set_text("")
                    goal.set_text("")
                    decision.set_text("")
                    state.update(folder=None, tickets={}, stamp=None)
                return True
            if follow.get_active():
                select.set_active(0)
            folder = paths[max(0, select.get_active())]
            stamp = (folder, (folder / "events.jsonl").stat().st_size)
            if stamp == state["stamp"]:
                return True
            if not follow.get_active() and state["folder"] == folder and state["stamp"]:
                return True
            records = list(rows(folder))
            tickets = group(records)
            status.set_text(summary(records))
            model, it = table.get_selection().get_selected()
            previous = model[it][0] if it is not None else 0
            current = (
                max(tickets)
                if follow.get_active() or folder != state["folder"]
                else previous
            )
            state.update(folder=folder, tickets=tickets, stamp=stamp)
            store.clear()
            for i, t in enumerate(sorted(tickets)):
                store.append([t, caption(t, tickets[t])])
                if t == current:
                    table.set_cursor(i)
                    table.scroll_to_cell(i, None, False, 0, 0)
        except (OSError, ValueError):
            status.set_text("No se pudo leer el registro local")
        finally:
            state["changing"] = False
        return True

    def manual(*_):
        if not state["changing"]:
            follow.set_active(False)
        return False

    def select_changed(*_):
        manual()
        refresh()

    def toggle(*_):
        if follow.get_active():
            state["stamp"] = None
            refresh()

    select.connect("changed", select_changed)
    table.connect("button-press-event", manual)
    table.connect("key-press-event", manual)
    table.get_selection().connect("changed", view)
    follow.connect("toggled", toggle)
    win.connect("destroy", lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    win.show_all()
    refresh()
    timer = GLib.timeout_add(500, refresh)
    win.connect("destroy", lambda *_: GLib.source_remove(timer))
    return win


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    if args.summary:
        for folder in sessions():
            records = list(rows(folder))
            print(folder.name, summary(records))
            for k, v in group(records).items():
                if k:
                    print(caption(k, v))
    else:
        app = window()
        from gi.repository import Gtk

        Gtk.main()
