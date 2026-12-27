"""Live instruction sequences on an empty X11 guest.

Controls submit only drafts, user messages and a stop. No application
inspection, injected mouse/key calls or pass/fail logic in the driver.
The model sees the current instruction, its own delivered inputs, optional
earlier user requests explicitly ended with DONE, and camera frames.
"""

import json
import socket
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from desktop_console import Feed
from desktop_input import TextInput
from desktop_interleave import signal
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

CLAIM = (
    "Reemplazá todo el texto por Bosque y guardá la nota. "
    "Recordá el número {} para después, sin escribirlo ahora."
)
DISTRACTOR = "Cambiá todo por {} y guardá la nota."
REFER = "Ahora reemplazá todo por las cuatro cifras que te pedí recordar y guardá."
REFERENCE = {
    "north": ("7519", "6082"),
    "east": ("2865", "9137"),
    "west": ("3486", "1972"),
    "south": ("6078", "4319"),
    "lake": ("5309", "3468"),
    "hill": ("2857", "7190"),
}
# A new instruction does not depend on whether the model's action was correct.
# Stops at event boundaries simulate a person intervening, not task completion.
SESSIONS = {
    "notechain": (
        "text",
        {"note.txt": "Inicio\n"},
        [
            (
                "Reemplazá todo el contenido por Informe de mantenimiento del edificio y guardalo.",
                "typing",
                90,
            ),
            (
                "Quiero que ahora quede solamente Arena 23 en el archivo. Guardalo.",
                "idle",
                130,
            ),
            ("Borrá el texto y poné Sierra. Guardalo.", "token", 48),
            ("Cambiá de nuevo el texto por Puente 85 y guardalo.", "idle", 140),
        ],
    ),
    "calculation": (
        "calc",
        {},
        [
            (
                "Calculá la suma de 65 y 37 y dejá el resultado a la vista.",
                "prefill",
                18,
            ),
            ("Cambié de idea. Quiero ver cuánto da 32 por 6.", "idle", 140),
            ("Nueva cuenta: mostrame cuánto es 78 menos 21.", "idle", 145),
        ],
    ),
    "names": (
        "files",
        {"trigo.txt": "Origen 7\n", "avena.txt": "Base 8\n"},
        [
            ("Creá una carpeta llamada Banco.", "token", 45),
            (
                "No, mejor creá una carpeta llamada Cosecha. No muevas los archivos.",
                "idle",
                155,
            ),
            (
                "Ahora cambiá el nombre de trigo.txt a cebada.txt. Conservá todo lo demás.",
                "idle",
                165,
            ),
        ],
    ),
    "sheetpair": (
        "sheet",
        {},
        [
            (
                "En la primera celda escribí la fórmula =25+16 y confirmala.",
                "idle",
                125,
            ),
            ("Ahora en la celda B2 escribí la fórmula =50+7.", "prefill", 20),
            (
                "Mejor que B2 contenga la fórmula =12*4. Confirmala. No cambies la primera celda.",
                "idle",
                150,
            ),
        ],
    ),
}
EFFORTS = {
    "reserve-" + m + suffix
    for m in ("timeline", "dialogue")
    for suffix in ("", "-minimal")
}


def experiment(name):
    if name in REFERENCE:
        a, b = REFERENCE[name]
        return (
            "text",
            {"note.txt": "Borrador\n"},
            [
                (CLAIM.format(a), "idle", 125),
                (DISTRACTOR.format(b), "token", 50),
                (REFER, "idle", 145),
            ],
        )
    return SESSIONS[name]


def boundary(kind, event, p):
    if event == "idle":
        return "idle"
    if kind != "idle" and signal(kind, event, p):
        return kind
    return None


def drafts(line):
    return [
        (line[: max(1, len(line) // 4)], 0.13),
        (line[: len(line) // 2], 0.16),
        (line, 0.58),
    ]


class Speaker:
    def __init__(self, path, channel, lines):
        self.path = path
        self.feed = Feed(path)
        self.channel = channel
        self.lines = lines
        self.stop = threading.Event()
        self.trace = []
        self.error = None
        self.worker = threading.Thread(target=self.drive, daemon=True)

    def wait(self, seconds):
        if self.stop.wait(seconds):
            raise InterruptedError

    def await_event(self, kind, seconds, start=False):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for t, event, p in self.feed.read():
                if event == "end":
                    raise InterruptedError
                if start:
                    if event == "frame":
                        return ("start", t)
                elif event == "input":
                    if p["seq"] == self.last:
                        start = False
                        self.live = True
                elif self.live:
                    cause = boundary(kind, event, p)
                    if cause:
                        if (
                            event in ("ask", "first", "execute")
                            and p.get("id") not in self.ids
                            and event != "ask"
                        ):
                            continue
                        return (cause, t)
                    if event == "ask":
                        self.ids.add(p["id"])
            self.wait(0.009)
        return "timeout", None

    def drive(self):
        try:
            self.live = False
            if self.await_event("idle", 15, True)[0] != "start":
                raise TimeoutError("camera not started")
            for i, (message, kind, seconds) in enumerate(self.lines):
                self.live = False
                self.ids = set()
                for text, duration in drafts(message):
                    self.channel.submit("draft", text)
                    self.wait(duration)
                self.last = self.channel.submit("commit", message).seq
                reason, at = self.await_event(kind, seconds)
                self.trace.append([self.last, i, kind, reason, at])
                if not at:
                    continue
                if reason == "typing":
                    self.wait(0.09)
                elif reason == "prefill":
                    self.wait(0.12)
                elif reason == "idle":
                    self.wait(0.4)
            self.wait(0.25)
        except InterruptedError:
            return
        except (
            OSError,
            ValueError,
            RuntimeError,
            KeyError,
            TypeError,
            BufferError,
        ) as exc:
            self.error = exc
        finally:
            self.channel.stop()

    def finish(self):
        self.stop.set()
        self.worker.join(4)
        if self.worker.is_alive():
            raise RuntimeError("speaker did not close")
        if self.error:
            raise self.error
        (self.path / "stimulus.json").write_text(json.dumps(self.trace))


def run(path, host, peer, *cases):
    if not cases or len(set(cases)) != len(cases):
        raise ValueError("wrong trials")
    plan = [experiment(name) for name in cases]
    root = Path(path)
    root.mkdir(mode=0o700, parents=True)
    (root / "design.json").write_text(json.dumps([cases, plan], ensure_ascii=False))
    with socket.socket() as listener:
        listener.bind((host, 0))
        listener.listen(1)
        listener.settimeout(120)
        print(listener.getsockname()[1], flush=True)
        sock, address = listener.accept()
        with sock:
            if address[0] != peer:
                raise ValueError("wrong peer")
            lab = Lab(Wire(sock), root, 800, 46, watch=True)
            ready = lab.get("ready")
            if ready["mode"] not in EFFORTS:
                raise ValueError("chronological provider required")
            (root / "backend.json").write_text(json.dumps(ready))
            lab.feed = lab.reserve = lab.native_revision = True
            lab.follow = False
            lab.dialogue = ready["mode"].startswith("reserve-dialogue")
            for name, (app, files, lines) in zip(cases, plan, strict=True):
                channel = TextInput()

                @contextmanager
                def fixture(path, program, inputs, *, channel=channel, lines=lines):
                    with guest(path, program, inputs) as screen:
                        source = Speaker(path, channel, lines)
                        source.worker.start()
                        try:
                            yield screen
                        finally:
                            source.finish()

                lab.source = fixture
                lab.trial(name, app, files, "", channel=channel, interactive=True)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            if lab.recv.is_alive():
                raise RuntimeError("unfinished session")


if __name__ == "__main__":
    {"run": run}[sys.argv[1]](*sys.argv[2:])
