"""One physical desktop, one connection, five goals and a spoken-style correction.

Fixture setup only. The immutable user messages are typed by the same
Speaker as in the text-stream tests. The next message depends only on the
clock / end-of-turn, never correctness or an application observation.
The application/checker outputs are not read while the agent is running.
"""

import hashlib
import json
import socket
import sys
from contextlib import contextmanager
from pathlib import Path

from desktop_audit import ensure
from desktop_conversation import Speaker
from desktop_input import TextInput
from desktop_run import Lab
from desktop_tandem import pair
from desktop_wire import Wire

VALUES = {
    "morning": ("24 + 17", "65 + 29", "87 - 26", "Loma", "abril.txt", "mayo.txt"),
    "evening": ("38 + 25", "96 - 58", "21 + 36", "Oeste", "calle.txt", "plaza.txt"),
    "garden": ("16 + 43", "27 + 46", "98 - 41", "Iris", "campo.txt", "tallo.txt"),
    "storm": ("55 - 13", "84 - 37", "26 + 48", "Nube", "viento.txt", "rocio.txt"),
    "coast": ("23 + 19", "67 + 18", "93 - 54", "Arena", "barco.txt", "faro.txt"),
}
CONTEXT = (
    "Hay tres ventanas. El teclado va a la ventana donde está el puntero del mouse. "
)
MODES = (
    "reason-minimal",
    "reserve-timeline-minimal",
    "reserve-dialogue-minimal",
    "motion-anchor-minimal",
    "motion-anchor-grouped-minimal",
    "journal2-anchor-minimal",
    "device-journal2-anchor-minimal",
)

# Experimental stimuli only. Their timing depends on public protocol events,
# never success, focus, the content of a proposal, or the visual answer.
REDIRECT = {
    "puerto": ("Apertura del puerto del sur", "Velero", "53 + 29", "costa.txt"),
    "valle": ("Inventario general del taller", "Pared", "91 - 34", "mesa.txt"),
}


def design(name):
    if name in REDIRECT:
        phrase, paused, math, old = REDIRECT[name]
        return {
            "series": name,
            "lines": [
                [
                    CONTEXT + f"Reemplazá el texto de la nota por {phrase} y guardala.",
                    "typing",
                    100,
                ],
                [
                    CONTEXT
                    + f"Pará de escribir. En Archivos creá una carpeta llamada {paused}.",
                    "token",
                    45,
                ],
                [
                    CONTEXT
                    + f"No, no crees la carpeta. En la calculadora resolvé {math}. Dejá la operación confirmada y visible. No edites la nota.",
                    "idle",
                    150,
                ],
                [
                    CONTEXT
                    + "Ahora reemplazá todo el contenido de la nota por el resultado que se ve en la calculadora. Guardá la nota. Mantené visible la operación y no toques los archivos.",
                    "idle",
                    150,
                ],
            ],
            "files": {old: "Archivo de prueba\n"},
            "note": "Pendiente\n",
        }
    draft, first, another, folder, old, new = VALUES[name]
    requests = [
        (
            f"En la calculadora resolvé {draft} y dejá el resultado visible.",
            "token",
            45,
        ),
        (
            f"No, en la calculadora resolvé {first} en su lugar y dejá el resultado visible.",
            "idle",
            150,
        ),
        (
            "En la nota de texto reemplazá todo el contenido por el número que se ve como resultado en la calculadora y guardá la nota.",
            "idle",
            150,
        ),
        (
            f"Ahora hacé una cuenta nueva en la calculadora: {another}. Dejá el resultado visible.",
            "idle",
            150,
        ),
        (f"En Archivos creá una carpeta llamada {folder}.", "idle", 150),
        (f"En Archivos cambiá el nombre de {old} a {new}.", "idle", 150),
    ]
    return {
        "series": name,
        "lines": [[CONTEXT + request, kind, sec] for request, kind, sec in requests],
        "files": {old: "Archivo de prueba\n"},
        "note": "Pendiente\n",
    }


def seal(series):
    return hashlib.sha256(
        json.dumps(design(series), sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def run(path, host, peer, series, *sides):
    announce = sides[:1] == ("pointer",)
    if announce:
        sides = sides[1:]
    ensure(sorted(sides) == ["left", "right"], "run both mirrored layouts")
    plan = design(series)
    root = Path(path)
    root.mkdir(parents=True, mode=0o700)
    (root / "design.json").write_text(
        json.dumps(
            {"plan": plan, "order": sides, "pointer": announce},
            ensure_ascii=False,
            indent=2,
        )
    )
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c:
            ensure(addr[0] == peer, "wrong peer")
            lab = Lab(Wire(c), root, 800, 48, watch=True)
            ready = lab.get("ready")
            mode = ready["mode"]
            ensure(mode in MODES, "unsupported mode")
            (root / "backend.json").write_text(json.dumps(ready))
            lab.native_revision = lab.feed = True
            lab.reserve = mode.startswith("reserve-")
            lab.dialogue = mode.startswith("reserve-dialogue")
            lab.follow = False
            for side in sides:
                channel = TextInput()

                @contextmanager
                def workspace(folder, program, files, *, reference, channel=channel):
                    with pair(folder, program, files, reference=reference) as screen:
                        stream = Speaker(folder, channel, plan["lines"])
                        stream.worker.start()
                        try:
                            yield screen
                        finally:
                            stream.finish()

                lab.source = workspace
                lab.trial(
                    "work" + side,
                    "counter",
                    plan["files"],
                    "",
                    reference=plan["note"],
                    channel=channel,
                    interactive=True,
                    announce_focus=announce,
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "consumer still active")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        for name in VALUES:
            print(name, seal(name))
    else:
        run(*sys.argv[1:])
