"""Head-to-head runs of the internal visual effort frame. No solutions.

Task fixtures and user requests stay on the Xvfb host. The application is
already open; there is no script of inputs, preferred shortcuts, retry
policy or checking of proposed gestures against the task.
"""

import hashlib
import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_run import DEV, Lab
from desktop_wire import Wire

CASES = ("note", "sum", "folder", "rename", "formula", "revise")
MODES = (
    "reason-fine-5",
    "reason-minimal",
    "reason-fine-2",
    "reason-fine-8",
    "reason-none",
)
REFERENCE = "reason-minimal"
DEVELOPMENT = dict(zip("ABCDE", MODES, strict=True))
CHECK = (
    ("F", "bosque", True),
    ("G", "bosque", False),
    ("H", "sierra", False),
    ("I", "sierra", True),
)
STIMULI = {
    "base": {name: DEV[name] for name in CASES},
    "bosque": {
        "note": (
            "text",
            {"note.txt": "Borrador\n"},
            "Guardá la nota después de reemplazar todo su texto por Lago 83.",
        ),
        "sum": (
            "calc",
            {},
            "Usá la calculadora para restar 34 a 86 y dejá visible el resultado.",
        ),
        "folder": (
            "files",
            {"piso.txt": "Ocho\n"},
            "Creá acá una carpeta que se llame Sendero. No cambies ningún archivo.",
        ),
        "rename": (
            "files",
            {"algas.txt": "Madera\n", "puma.txt": "Azufre\n"},
            "Renombrá únicamente el archivo de la izquierda como brisa.txt. No cambies el otro.",
        ),
        "formula": (
            "sheet",
            {},
            "Poné la fórmula =59+14 en B2 de la hoja de cálculo. Confirmala.",
        ),
        "revise": (
            "text",
            {"note.txt": "Versión inicial\n"},
            "Dejá solo Loma en esta nota y guardala.",
            "Pará. Mejor reemplazá todo por Costa 12 y guardá el archivo.",
        ),
    },
    "sierra": {
        "note": (
            "text",
            {"note.txt": "Texto sin revisar\n"},
            "Actualizá esta nota para que contenga solamente Pase 57 y guardala.",
        ),
        "sum": (
            "calc",
            {},
            "Resolvé 65 + 27 usando la calculadora. Que quede el resultado en pantalla.",
        ),
        "folder": (
            "files",
            {"papel.txt": "Nota\n"},
            "Agregá una carpeta llamada Cedro en este directorio y conservá los archivos actuales.",
        ),
        "rename": (
            "files",
            {"cable.txt": "Tengo\n", "metal.txt": "Mango\n"},
            "En la ventana de Archivos cambiá solo el nombre del archivo de la derecha a nube.txt. Dejá el de la izquierda como está.",
        ),
        "formula": (
            "sheet",
            {},
            "Escribí =15*4 en C2 y confirmá la fórmula para ver el resultado.",
        ),
        "revise": (
            "text",
            {"note.txt": "No definitivo\n"},
            "Guardá la nota con el texto Mediodia.",
            "Cambio de planes: reemplazá todo por Tarde 47 y guardalo.",
        ),
    },
}


def design(series):
    return json.loads(
        json.dumps(
            {"series": series, "cases": STIMULI[series], "width": 800, "steps": 8}
        )
    )


def freeze(series):
    return hashlib.sha256(
        json.dumps(
            design(series), sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def run(path, host, peer, series, mode):
    ensure(mode in MODES, "unexpected configuration")
    spec = design(series)
    dest = Path(path)
    dest.mkdir(mode=0o700, parents=True)
    (dest / "design.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, origin = s.accept()
        with c:
            ensure(origin[0] == peer, "unexpected peer")
            client = Lab(Wire(c), dest, spec["width"], spec["steps"], watch=True)
            expected = {
                "event": "ready",
                "mode": mode,
                "binary": "realtime23",
                "backend": "Inkling",
            }
            ensure(client.get("ready") == expected, "different backend")
            (dest / "backend.json").write_text(json.dumps(expected))
            client.native_revision = client.feed = True
            client.follow = False
            client.timeout = 258
            for name in CASES:
                client.trial("eff" + name, *spec["cases"][name])
            client.out.send("end")
            client.get("bye")
            client.out.close()
            client.recv.join(6)
            ensure(not client.recv.is_alive(), "unclosed session")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(json.dumps({s: freeze(s) for s in STIMULI}))
    elif sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit("freeze|run DIR HOST PEER SERIES MODE")
