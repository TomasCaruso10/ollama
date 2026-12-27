"""Sealed validation fixtures. No answer key or action hints here.

Choose and record a candidate before exposing any of these cases. The model
gets just the instructions, current screen and observed interaction history.
"""

import hashlib
import json
import socket
import sys
from pathlib import Path

from desktop_run import Lab
from desktop_wire import Wire

SEALED = {
    "receipt": (
        "text",
        {"note.txt": "Taller 14\n"},
        "Actualizá esta nota y guardala. El contenido completo debe ser Taller 36.",
    ),
    "difference": ("calc", {}, "Quiero ver cuánto da 94 menos 38 en esta calculadora."),
    "workshop": (
        "files",
        {"aviso.txt": "Ruta azul\n"},
        "Dejá el archivo como está y agregá una carpeta llamada Faro Azul dentro de esta ubicación.",
    ),
    "sky": (
        "files",
        {"agua.txt": "Caja 33\n", "humo.txt": "Base 91\n"},
        "En Archivos cambiá solamente el nombre del archivo que se ve a la derecha. El nombre nuevo es cielo.txt.",
    ),
    "budget": (
        "sheet",
        {},
        "En la celda C3 de esta planilla colocá la fórmula =28+46 y confirmala. Dejá visible el resultado.",
    ),
}
WIDTH = 800
LIMIT = 10


def serialized():
    return (
        json.dumps(
            {"tasks": SEALED, "width": WIDTH, "limit": LIMIT, "watch": True},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


def lock(path):
    with Path(path).open("x") as f:
        f.write(serialized())
    print(hashlib.sha256(Path(path).read_bytes()).hexdigest())


def run(path, host, peer, approval):
    root = Path(path)
    data = (root.parent / "sealed.json").read_text()
    if data != serialized():
        raise ValueError("changed validation cases")
    candidate = json.loads((root.parent / approval).read_text())
    if hashlib.sha256(data.encode()).hexdigest() != candidate["sealed_sha256"]:
        raise ValueError("different exam")
    root.mkdir(parents=True, mode=0o700)
    (root / "candidate.json").write_text(json.dumps(candidate))
    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(1)
        server.settimeout(120)
        print(server.getsockname()[1], flush=True)
        conn, address = server.accept()
        with conn:
            if address[0] != peer:
                raise ValueError("unknown peer")
            lab = Lab(Wire(conn), root, WIDTH, LIMIT, watch=True)
            ready = lab.get("ready")
            if (
                ready["mode"] != candidate["mode"]
                or ready["binary"] != candidate["binary"]
            ):
                raise ValueError("candidate changed")
            lab.timeout = 380
            lab.native_revision = ready["mode"].startswith(
                ("reason", "journal", "reserve")
            )
            lab.feed = lab.native_revision
            lab.follow = False
            (root / "backend.json").write_text(json.dumps(ready))
            for name, trial in SEALED.items():
                lab.trial(name, *trial)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            if lab.recv.is_alive():
                raise RuntimeError("open receiver")


if __name__ == "__main__":
    {"lock": lock, "run": run}[sys.argv[1]](*sys.argv[2:])
