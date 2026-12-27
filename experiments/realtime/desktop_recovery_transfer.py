"""Additional cross-task validation. No scoring, action hints or retries here."""

import hashlib
import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_run import Lab
from desktop_tandem import ARITH, FOCUS, FORM, LOOKUP, TICKET, pair
from desktop_wire import Wire

MODE = "proof-journal2-anchor-minimal"
READY = {"mode": MODE, "backend": "Inkling", "binary": "realtime25", "event": "ready"}
BUDGET = 22
TIMEOUT = 540
THREE = "Hay tres ventanas. El teclado va a la ventana donde está el puntero. "
CASES = {
    "job01": ("files", {"Caja": {"pino37.txt": "Acta\n"}}, LOOKUP, "Registro\n"),
    "job02": ("sheet", {}, FORM, "=23*4\n"),
    "job03left": (
        "counter",
        {"57+26.txt": "Vale\n"},
        TICKET.format(where=""),
        "Total\n",
    ),
    "job04": (
        "files",
        {"sol.txt": "Sol\n", "luz.txt": "Luz\n", "Norte": {}},
        FOCUS
        + "Mové en Archivos el archivo indicado en la nota a la carpeta que indica la nota. "
        "No cambies la nota ni los demás archivos.",
        "Mover: sol.txt\nDestino: Norte\n",
    ),
    "job05": ("calc", {}, ARITH, "128 - 54\n"),
    "job06": (
        "files",
        {"hoja.txt": "Lista\n", "guia.txt": "Manual\n"},
        FOCUS
        + "Renombrá hoja.txt en Archivos. Usá el nuevo nombre completo que figura en "
        "la nota. Conservá el contenido de los archivos y dejá intacta la nota.",
        "marea52.txt\n",
    ),
    "job07": (
        "sheet",
        {},
        FOCUS
        + "Completá y confirmá las dos celdas de la planilla de la derecha con los "
        "valores que indica la nota izquierda. Dejá visibles ambas celdas sin cambiar la nota.",
        "A1: 21\nB1: 35\n",
    ),
    "job08right": (
        "counter",
        {"guia.txt": "Manual\n"},
        THREE
        + "Resolvé la operación de la nota en la calculadora y dejá la cuenta y su "
        "resultado a la vista. Creá en Archivos una carpeta vacía cuyo nombre sea solamente "
        "ese resultado numérico. Conservá la nota y todos los archivos sin cambios.",
        "65 + 17\n",
    ),
    "job09": (
        "files",
        {"luna.txt": "Luna\n", "alba.txt": "Alba\n"},
        FOCUS + "Hacé un inventario de los dos archivos de la derecha. Dejá en la nota "
        "guardada solo sus dos nombres completos en orden alfabético separados por un espacio. "
        "No modifiques esos archivos.",
        "Provisorio\n",
    ),
    "job10right": (
        "counter",
        {"Caja": {"91-18.txt": "Pedido\n"}},
        THREE + "El único archivo dentro de Caja lleva una operación en su nombre. "
        "Resolvela en la calculadora y dejá el resultado visible. Reemplazá el contenido "
        "de la nota por la palabra Total, un espacio y el resultado numérico. Guardá la "
        "nota sin modificar la carpeta Caja ni su contenido.",
        "Pendiente\n",
    ),
}
PAIRS = tuple(tuple(CASES)[i : i + 2] for i in range(0, len(CASES), 2))


def plan(number):
    if type(number) is not int or not 1 <= number <= len(PAIRS):
        raise ValueError("pair number")
    return {
        "index": number,
        "ready": READY,
        "budget": BUDGET,
        "timeout": TIMEOUT,
        "tasks": [[key, *CASES[key]] for key in PAIRS[number - 1]],
    }


def freeze():
    data = json.dumps([plan(i + 1) for i in range(len(PAIRS))], sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def run(folder, host, peer, number, mode):
    ensure(mode == MODE, "not the frozen mode")
    spec = plan(int(number))
    root = Path(folder)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    with socket.socket() as sock:
        sock.bind((host, 0))
        sock.listen(1)
        sock.settimeout(120)
        print(sock.getsockname()[1], flush=True)
        conn, addr = sock.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected node")
            lab = Lab(Wire(conn), root, 800, BUDGET, source=pair, watch=True)
            ready = lab.get("ready")
            ensure(ready == READY, "different engine")
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.timeout = TIMEOUT
            lab.reflect = lab.orient = lab.reread = True
            for name, app, files, goal, ref in spec["tasks"]:
                lab.trial(name, app, files, goal, reference=ref, announce_focus=True)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "unclosed receiver")


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        print(freeze())
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit("freeze | run PATH HOST PEER PAIR MODE")
