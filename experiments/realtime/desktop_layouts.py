"""Crossed application layouts. Only the fixture knows the placement.

The same instruction runs on both arrangements. A single X11 placement
of the guest windows happens before the first frame. After this the only
physical actor is Lab. No application metadata is supplied to the model.
"""

import contextlib
import hashlib
import json
import random
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_lab import guest
from desktop_run import Lab
from desktop_tandem import FOCUS, Pointer
from desktop_wire import Wire

REQUESTS = {
    "drawer": FOCUS
    + "Abrí la carpeta Caja en Archivos. Escribí en la nota el nombre completo del único archivo adentro, incluida la extensión, reemplazando todo el texto de la nota. Guardá la nota y dejá Caja abierta sin modificar los archivos.",
    "invoice": FOCUS
    + "Resolvé en la calculadora la cuenta escrita en la nota y dejá el resultado en pantalla. Reemplazá todo el contenido de la nota por el número resultante y guardala.",
    "ledger": FOCUS
    + "Ingresá la fórmula de la nota en la celda A1 de la planilla y confirmala. Dejá el resultado visible. En la nota reemplazá todo por el número que resultó y guardala.",
}
STIMULI = {
    "drawer": ("files", ("brisa32.txt", "norte71.txt")),
    "invoice": ("calc", ("84 + 39", "97 - 68")),
    "ledger": ("sheet", ("=29+58", "=23*7")),
}
SUITES = {"pilot": 35989, "held": 802057}
MODES = (
    "reason",
    "reason-minimal",
    "reason-none",
    "journal2-minimal",
    "journal2-anchor-minimal",
    "motion-anchor-minimal",
    "motion-minimal",
    "journal2-resume-minimal",
)


def layout(suite):
    pos = list(SUITES).index(suite)
    cases = []
    for name, (program, values) in STIMULI.items():
        text = values[pos]
        files = {"Caja": {text: "documento de prueba\n"}} if program == "files" else {}
        ref = "Pendiente\n" if files else text + "\n"
        for side in ("left", "right"):
            cases.append(
                {
                    "tag": name + str(pos) + side,
                    "family": name,
                    "app": program,
                    "reference": ref,
                    "files": files,
                    "app_side": side,
                    "goal": REQUESTS[name],
                }
            )
    random.Random(SUITES[suite]).shuffle(cases)
    return {"suite": suite, "seed": SUITES[suite], "tasks": cases}


def encode(plan):
    return json.dumps(
        plan, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def fingerprint(plan):
    return hashlib.sha256(encode(plan)).hexdigest()


@contextlib.contextmanager
def crossed(path, program, fixtures, *, reference, side):
    with guest(path, program, fixtures, reference=reference) as sc:
        # Find only the two large rectangles placed by the guest constructor.
        # No title, application identity, object tree or document is read.
        import time

        from Xlib import X, error

        ensure(side in ("left", "right"), "unknown placement")
        by_rect = {}
        for win in sc.root.query_tree().children:
            try:
                rect = win.get_geometry()
                if (
                    win.get_attributes().map_state == X.IsViewable
                    and rect.width > 400
                    and rect.height > 400
                ):
                    by_rect[rect.x] = win
            except error.BadWindow:
                pass
        ensure(set(by_rect) == {0, 206}, "unexpected placement")
        if side == "left":
            by_rect[206].configure(x=0)
            by_rect[0].configure(x=594)
            sc.d.sync()
        shown = Pointer(sc)
        time.sleep(0.45)
        start = shown.image()
        start.save(path / "initial-view.png")
        yield shown
        shown.image().save(path / "final-view.png")


def run(path, host, peer, suite):
    root = Path(path)
    root.mkdir(mode=0o700, parents=True)
    plan = layout(suite)
    (root / "design.json").write_bytes(encode(plan))
    mapping = {r["tag"]: r["app_side"] for r in plan["tasks"]}

    def source(folder, program, files, *, reference):
        return crossed(
            folder, program, files, reference=reference, side=mapping[folder.name]
        )

    with socket.socket() as tcp:
        tcp.bind((host, 0))
        tcp.listen(1)
        tcp.settimeout(120)
        print(tcp.getsockname()[1], flush=True)
        conn, addr = tcp.accept()
        with conn:
            ensure(addr[0] == peer, "wrong peer")
            lab = Lab(Wire(conn), root, 800, 13, source=source, watch=True)
            ready = lab.get("ready")
            ensure(ready["mode"] in MODES, "requires native session")
            lab.timeout = 370
            lab.native_revision = lab.feed = True
            lab.follow = False
            (root / "backend.json").write_text(json.dumps(ready))
            for c in plan["tasks"]:
                lab.trial(
                    c["tag"], c["app"], c["files"], c["goal"], reference=c["reference"]
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "incomplete closure")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        root = Path(sys.argv[2])
        for suite in SUITES:
            plan = layout(suite)
            with (root / (suite + ".deskplan")).open("xb") as out:
                out.write(encode(plan))
            print(suite, fingerprint(plan))
    else:
        run(*sys.argv[2:])
