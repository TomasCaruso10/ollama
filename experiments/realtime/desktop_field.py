"""Five blind desktop tasks. Neither this module nor its keys travel to a model.

Fixtures only. One initial text, one prepared desktop, no reference control
or scene intervention after setup. Evaluation is done *after* disconnection.
"""

import json
import socket
import sys
from hashlib import sha256
from pathlib import Path

from desktop_audit import ensure
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

# The same intent on different data. No desired action sequences, click targets,
# object identities, UI trees, focus metadata or application automation.
TASKS = {
    "ticket": "En la nota dejá solamente las cuatro cifras del remito actual y guardala. Quitá el resto del texto.",
    "parcel": "En Archivos mové el único archivo cuyo nombre empieza con m a la carpeta Entrada. Conservá los nombres y todo lo demás.",
    "total": "Calculá en la calculadora el precio total de las unidades indicadas en la nota visible a la izquierda y dejá el resultado en pantalla. No cambies la nota.",
    "rows": "En la planilla de la derecha poné el valor de Norte en B2 y el de Sur en B3, según la nota de la izquierda. Confirmá los dos números sin alterar la nota.",
    "sign": "En la nota de la derecha reemplazá solamente la palabra PENDIENTE por el destino que figura en la nota de la izquierda. Mantené todo el resto como está y guardá el documento de la derecha.",
}
MODES = (
    "reason-minimal",
    "reason",
    "journal2-anchor-minimal",
    "motion-anchor-grouped-minimal",
)
VALUES = {
    "river": (
        "Anterior: 3701\nRemito actual: 4286\nCaja: 2335\n",
        ("mapa.txt", "ruta.txt"),
        "Unidades: 8\nPrecio unitario: 17\n",
        "Sur: 26\nNorte: 53\n",
        "Destino: Sur\nOrigen: Lima\n",
        "Guia 405 | PENDIENTE | lote 52\n",
    ),
    "hill": (
        "Remito actual: 5719\nAnterior: 8294\nCaja: 1665\n",
        ("mesa.txt", "banco.txt"),
        "Precio unitario: 23\nUnidades: 7\n",
        "Norte: 74\nSur: 31\n",
        "Origen: Sol\nDestino: Oeste\n",
        "Guia 731 | PENDIENTE | lote 29\n",
    ),
    "grove": (
        "Caja: 4538\nAnterior: 7740\nRemito actual: 2956\n",
        ("muelle.txt", "orilla.txt"),
        "Precio unitario: 19\nUnidades: 6\n",
        "Sur: 83\nNorte: 42\n",
        "Destino: Costa\nOrigen: Isla\n",
        "Guia 823 | PENDIENTE | lote 61\n",
    ),
}


def plan(series):
    initial, files, ref, table, source, letter = VALUES[series]
    m, n = files
    return {
        "ticket": ["text", {"note.txt": initial}, None],
        "parcel": ["files", {m: "Dos hojas\n", n: "Una hoja\n", "Entrada": {}}, None],
        "total": ["calc", {}, ref],
        "rows": ["sheet", {}, table],
        "sign": ["text", {"note.txt": letter}, source],
    }


def design(series):
    return {"series": series, "cases": plan(series), "requests": TASKS, "budget": 11}


def freeze(series):
    return sha256(
        json.dumps(design(series), ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def demo(dest, series):
    root = Path(dest)
    root.mkdir(mode=0o700, parents=True)
    for task, (program, files, reference) in plan(series).items():
        with guest(root / task, program, files, reference=reference) as screen:
            ensure(screen.image().size == (800, 600), "image dimensions")
        print(task, flush=True)


def run(dest, host, peer, series):
    spec = design(series)
    root = Path(dest)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(c), root, 800, spec["budget"], watch=True)
            ready = lab.get("ready")
            ensure(ready["mode"] in MODES, "unsupported route")
            (root / "backend.json").write_text(json.dumps(ready))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.timeout = 293
            for name, (program, files, reference) in spec["cases"].items():
                lab.trial(name, program, files, TASKS[name], reference=reference)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "open stream")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        for series in VALUES:
            print(series, freeze(series))
    else:
        {"demo": demo, "run": run}[sys.argv[1]](*sys.argv[2:])
