"""Isolated three-window trials. No per-step instructions or grading in the loop."""

import hashlib
import json
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_brief import CONFIGS, GOAL, spec
from desktop_run import Lab
from desktop_tandem import pair
from desktop_wire import Wire

HOLD = {
    "uno": ("Carpeta: Duna\nCuenta: 63 + 24\n", "Cuenta: 78 - 26\nCarpeta: Sauce\n"),
    "dos": ("Cuenta: 95 - 38\nCarpeta: Isla\n", "Carpeta: Brisa\nCuenta: 46 + 35\n"),
    "tres": ("Carpeta: Nube\nCuenta: 82 - 23\n", "Cuenta: 38 + 56\nCarpeta: Trigo\n"),
    "cuatro": (
        "Cuenta: 49 + 32\nCarpeta: Loma\n",
        "Carpeta: Marfil\nCuenta: 94 - 27\n",
    ),
    "cinco": ("Cuenta: 87 - 34\nCarpeta: Cobre\n", "Carpeta: Roble\nCuenta: 29 + 39\n"),
}
SIDES = ("left", "right")
REFERENCE = "envelope-journal2-anchor-minimal"


def design(name):
    if name in CONFIGS:
        return spec(name)
    return {
        **spec("marea"),
        "series": name,
        "fixtures": dict(zip(SIDES, HOLD[name], strict=True)),
        "order": list(reversed(SIDES)) if name in ("dos", "cuatro") else list(SIDES),
    }


def freeze():
    data = json.dumps([design(k) for k in HOLD], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def run(folder, host, peer, name, mode):
    plan = design(name)
    root = Path(folder)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        conn, address = listener.accept()
        with conn:
            ensure(address[0] == peer, "unexpected peer")
            lab = Lab(
                Wire(conn), root, plan["width"], plan["budget"], source=pair, watch=True
            )
            ready = lab.get("ready")
            ensure(
                ready
                == {
                    "backend": "Inkling",
                    "event": "ready",
                    "binary": "realtime25",
                    "mode": mode,
                },
                "wrong engine",
            )
            (root / "backend.json").write_text(json.dumps(ready, indent=2))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.timeout = 540
            lab.reflect = mode.startswith(
                ("reflect-", "keys-", "map-", "aim-", "cursor-", "proof-")
            )
            lab.orient = mode.startswith(("map-", "aim-", "cursor-", "proof-"))
            lab.reread = mode.startswith("proof-")
            for side in plan["order"]:
                lab.trial(
                    "brief" + side,
                    "counter",
                    plan["files"],
                    GOAL,
                    reference=plan["fixtures"][side],
                    announce_focus=True,
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "unclosed receiver")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        print(freeze())
    elif sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit("freeze | run PATH HOST PEER SERIES MODE")
