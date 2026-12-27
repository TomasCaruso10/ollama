"""Two or three independent, interactive applications. No window-management loop.

X11 itself follows the physical pointer. The placement and keyboard policy
are set once before the first observation. The only additional image data
is the X server's own cursor. For the drawer tasks the requested filename
isn't visible until the model exposes it. These are setup fixtures, not plans.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from PIL import Image

from desktop_lab import X, guest
from desktop_run import Lab
from desktop_wire import Wire

FOCUS = "Hay dos ventanas. El teclado va a la ventana donde está el puntero del mouse. "
LOOKUP = FOCUS + (
    "Abrí la carpeta Caja que se ve en Archivos a la derecha. "
    "Reemplazá el contenido de la nota de la izquierda por el nombre completo "
    "del único archivo que encuentres dentro de Caja, incluida la extensión. "
    "Guardá esa nota y dejá la carpeta abierta, sin modificar sus archivos."
)
ARITH = FOCUS + (
    "Usá la calculadora de la derecha para resolver la cuenta de la nota izquierda. "
    "Dejá el resultado visible en la calculadora. Reemplazá el contenido de la nota "
    "izquierda por el resultado numérico y guardá esa nota."
)
FORM = FOCUS + (
    "Ingresá la fórmula que ves en la nota izquierda en la celda A1 de la planilla "
    "de la derecha y confirmala. Reemplazá el contenido de la nota izquierda por "
    "el resultado numérico que muestra la celda y guardá la nota."
)
CASES = {
    "boxa": ("files", {"Caja": {"rio64.txt": "Dato\n"}}, LOOKUP, "Pendiente\n"),
    "boxb": ("files", {"Caja": {"luz28.txt": "Dato\n"}}, LOOKUP, "Pendiente\n"),
    "adda": ("calc", {}, ARITH, "69 + 34\n"),
    "addb": ("calc", {}, ARITH, "86 - 17\n"),
    "formsa": ("sheet", {}, FORM, "=14*8\n"),
    "formsb": ("sheet", {}, FORM, "=37+58\n"),
}

TICKET = (
    "Hay tres ventanas. El teclado va a la ventana donde está el puntero. "
    "La cuenta está en el nombre de un archivo de texto en Archivos{where}. "
    "Resolvela en la calculadora y dejá el resultado a la vista. "
    "En el editor reemplazá todo el contenido de la nota por el resultado numérico y guardala. "
    "No modifiques el archivo de la cuenta."
)
CARDS = {
    "ticket": ("73+28.txt", False),
    "bill": ("92-35.txt", False),
    "cart": ("48+27.txt", True),
    "carton": ("86-23.txt", True),
}
# Separate series for a fixed paired evaluation after development. These
# are guest documents, never instructions or metadata for the provider.
TRANSFER = {
    "slate": ("62+24.txt", False),
    "frost": ("83-16.txt", False),
    "surf": ("47+32.txt", False),
    "clay": ("76-45.txt", False),
    "birch": ("39+44.txt", True),
    "spruce": ("93-21.txt", True),
    "ash": ("54+14.txt", True),
    "cedar": ("89-47.txt", True),
}
for name, (filename, nested) in (CARDS | TRANSFER).items():
    for side in ("left", "right"):
        card = {filename: "Pedido\n"}
        CASES[name + side] = (
            "counter",
            {"Caja": card} if nested else card,
            TICKET.format(where=", dentro de la carpeta Caja" if nested else ""),
            "Total\n",
        )


def place_counter(sc, side):
    """Arrange once, before starting capture. Not used again by the agent."""
    from Xlib import error

    if side not in ("left", "right"):
        raise ValueError("bad orientation")
    rects = {
        # The GNOME calculator's natural height is 616. Centre it so
        # only the outer margins fall outside the guest's 600 pixels.
        "gnome-calculator": (0 if side == "left" else 420, -8, 380, 616),
        "org.gnome.Nautilus": (380 if side == "left" else 0, 0, 420, 380),
        "gnome-text-editor": (380 if side == "left" else 0, 380, 420, 220),
    }
    for _ in range(100):
        windows = {}
        for w in sc.root.query_tree().children:
            try:
                cls = w.get_wm_class()
                if (
                    cls
                    and cls[0] in rects
                    and w.get_attributes().map_state == X.IsViewable
                    and w.get_geometry().width > 160
                ):
                    if cls[0] in windows:
                        raise RuntimeError("multiple windows for one application")
                    windows[cls[0]] = w
            except error.BadWindow:
                continue
        if windows.keys() == rects.keys():
            break
        time.sleep(0.05)
    else:
        raise TimeoutError("three applications not ready")
    for name, (x, y, width, height) in rects.items():
        windows[name].configure(
            x=x, y=y, width=width, height=height, stack_mode=X.Above
        )
    sc.d.sync()
    time.sleep(0.75)
    for name, expected in rects.items():
        g = windows[name].get_geometry()
        if (g.x, g.y, g.width, g.height) != expected:
            raise RuntimeError(
                "unexpected initial geometry: "
                + name
                + " "
                + str((g.x, g.y, g.width, g.height))
            )


def cursor_image(cursor):
    if (
        not 1 <= cursor.width <= 256
        or not 1 <= cursor.height <= 256
        or len(cursor.cursor_image) != cursor.width * cursor.height
    ):
        raise ValueError("invalid server cursor")
    # XFixes: premultiplied ARGB32; Pillow: premultiplied RGBa bytes.
    bits = bytearray()
    for pixel in cursor.cursor_image:
        bits.extend((pixel >> 16 & 255, pixel >> 8 & 255, pixel & 255, pixel >> 24))
    return Image.frombytes("RGBa", (cursor.width, cursor.height), bytes(bits)).convert(
        "RGBA"
    )


class Pointer:
    # A property of the device configuration below, not a window lookup.
    focus_policy = "pointer"

    def __init__(self, sc):
        self.screen = sc
        self.actor = sc.actor
        if (
            not sc.d.has_extension("XFIXES")
            or sc.d.xfixes_query_version().major_version < 2
        ):
            raise RuntimeError("no XFixes cursor")
        sc.d.set_input_focus(X.PointerRoot, X.RevertToPointerRoot, X.CurrentTime)
        sc.d.sync()

    def image(self):
        background = self.screen.image()
        cursor = self.screen.d.xfixes_get_cursor_image(self.screen.root)
        shape = cursor_image(cursor)
        background.paste(shape, (cursor.x - cursor.xhot, cursor.y - cursor.yhot), shape)
        return background


@contextlib.contextmanager
def pair(path, program, files, *, reference):
    with guest(path, program, files, reference=reference) as sc:
        if program == "counter":
            place_counter(sc, "right" if path.name.endswith("right") else "left")
        display = Pointer(sc)
        display.image().save(path / "initial-view.png")
        yield display
        display.image().save(path / "final-view.png")


def run(path, host, peer, *names):
    path = Path(path)
    path.mkdir(parents=True, mode=0o700)
    if not names or len(set(names)) != len(names) or any(n not in CASES for n in names):
        raise ValueError("invalid trial")
    (path / "cases.json").write_text(
        json.dumps({k: CASES[k] for k in names}, ensure_ascii=False)
    )
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        conn, addr = listener.accept()
        with conn:
            if addr[0] != peer:
                raise ValueError("unknown peer")
            lab = Lab(Wire(conn), path, 800, 14, source=pair, watch=True)
            ready = lab.get("ready")
            lab.timeout = 380
            lab.native_revision = (
                ready["mode"].startswith(("reason", "journal", "reserve", "motion"))
                or ready["mode"] == "revise"
            )
            lab.feed = lab.native_revision
            lab.follow = False
            (path / "backend.json").write_text(json.dumps(ready))
            for name in names:
                kind, files, goal, reference = CASES[name]
                lab.trial(name, kind, files, goal, reference=reference)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            if lab.recv.is_alive():
                raise RuntimeError("open receiver")


if __name__ == "__main__":
    run(*sys.argv[1:])
