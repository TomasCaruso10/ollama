"""One request for an entire workspace. No scripted actions or external messages.

Run a pair of mirrored desks, reset the session between them, no interventions
once the desktop is ready. Only the initial goal is typed. See ENCARGO.md.
"""

import hashlib
import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_run import Lab
from desktop_tandem import pair
from desktop_wire import Wire

MODES = ("reason-minimal", "journal2-anchor-minimal")
ALLOCATED = tuple(mode + "-cap256" for mode in MODES)
CONTRACTS = (
    "envelope-journal2-anchor-minimal",
    "device-journal2-anchor-minimal",
    "device-reason-minimal",
    "device-reason-none",
    "device-reason-fine-2",
    "device-reason-fine-5",
    "device-reason-fine-8",
)


def binary(mode):
    from desktop_contract import capacity

    base, extra = capacity(mode)
    if extra:
        ensure(base in CONTRACTS + MODES, "mode")
        return "realtime24"
    if mode in CONTRACTS:
        return "realtime23"
    ensure(mode in MODES + ALLOCATED, "mode")
    return "realtime22"


CONFIGS = {
    "marea": {
        "left": "Carpeta: Puma\nCuenta: 67 + 25\n",
        "right": "Carpeta: Lima\nCuenta: 84 - 19\n",
    },
    "playa": {
        "left": "Cuenta: 96 - 43\nCarpeta: Cerro\n",
        "right": "Cuenta: 37 + 48\nCarpeta: Pino\n",
    },
    "prado": {
        "left": "Cuenta: 76 - 28\nCarpeta: Valle\n",
        "right": "Carpeta: Orilla\nCuenta: 54 + 29\n",
    },
    "pampa": {
        "left": "Carpeta: Lago\nCuenta: 58 + 36\n",
        "right": "Cuenta: 81 - 32\nCarpeta: Monte\n",
    },
}
GOAL = "Procesá la ficha que se ve en la nota. Creá en Archivos la carpeta que indica la ficha, resolvé su cuenta en la calculadora y dejá en la nota guardada solo el resultado. Dejá el resultado visible en la calculadora y conservá los archivos existentes."
RUNS = {
    "A": ("marea", MODES[0]),
    "B": ("marea", MODES[1]),
    "C": ("playa", MODES[1]),
    "D": ("playa", MODES[0]),
}


def spec(name):
    cards = CONFIGS[name.removeprefix("espejo")]
    if name.startswith("espejo"):
        ensure(name in ("espejomarea", "espejoplaya"), "unexpected mirror")
        cards = {"left": cards["right"], "right": cards["left"]}
    return {
        "series": name,
        "brief": GOAL,
        "fixtures": cards,
        "files": {"guia.txt": "Original\n"},
        "width": 800,
        "budget": 22,
        "focus": True,
        "order": ["left", "right"]
        if name in ("marea", "pampa", "espejoplaya")
        else ["right", "left"],
    }


def freeze():
    return hashlib.sha256(
        json.dumps(
            [[key, mode, spec(name)] for key, (name, mode) in RUNS.items()],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def run(path, host, peer, name, mode):
    design = spec(name)
    chosen = binary(mode)
    root = Path(path)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps(design, ensure_ascii=False, indent=2))
    with socket.socket() as sock:
        sock.bind((host, 0))
        sock.listen(1)
        sock.settimeout(120)
        print(sock.getsockname()[1], flush=True)
        conn, addr = sock.accept()
        with conn:
            ensure(addr[0] == peer, "wrong peer")
            lab = Lab(
                Wire(conn),
                root,
                design["width"],
                design["budget"],
                source=pair,
                watch=True,
            )
            ready = lab.get("ready")
            ensure(
                ready
                == {
                    "backend": "Inkling",
                    "event": "ready",
                    "binary": chosen,
                    "mode": mode,
                },
                "wrong mode",
            )
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.timeout = 540
            for side in design["order"]:
                lab.trial(
                    "brief" + side,
                    "counter",
                    design["files"],
                    design["brief"],
                    reference=design["fixtures"][side],
                    announce_focus=design["focus"],
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "open stream")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(freeze())
    elif sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit("freeze | run DIR HOST PEER SERIES MODE")
