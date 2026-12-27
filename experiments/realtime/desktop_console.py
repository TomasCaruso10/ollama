"""Local live monitor. No capture or control of the user's desktop.

The panel edits the same revision stream as stdin. It can see only the
isolated application's experiment directory and never decides a key or click.
"""

import argparse
import base64
import contextlib
import io
import json
import queue
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path

from PIL import Image

from desktop_lab import PROGRAMS

BG = "#101823"
CARD = "#182535"
TEXT = "#eef4fa"
MUTED = "#acbed3"
MINT = "#66e6cb"
WARN = "#ffa58b"


class Feed:
    def __init__(self, path):
        self.path = path
        self.pos = 0

    def read(self):
        events = self.path / "events.jsonl"
        if not events.exists():
            return
        with events.open("rb") as f:
            f.seek(self.pos)
            for line in f:
                if not line.endswith(b"\n"):
                    break
                self.pos += len(line)
                yield json.loads(line)

    def image(self, sha):
        if not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise ValueError("bad frame id")
        buf = io.BytesIO()
        with Image.open(self.path / (sha + ".jpg")) as raw:
            if raw.size != (800, 600):
                raise ValueError("not the live desktop size")
            raw.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue())


def revision(kind, text=""):
    if len(text) > 2048 or kind not in ("draft", "commit", "stop"):
        raise ValueError("invalid revision")
    if kind == "commit" and not text.strip():
        raise ValueError("empty goal")
    return json.dumps({"kind": kind, "text": text}, ensure_ascii=False) + "\n"


class Panel:
    def __init__(
        self,
        root,
        program,
        path,
        send,
        *,
        pointer_pause=False,
        voice_source=None,
        terra=False,
    ):
        self.root = root
        self.send = send
        self.terra = terra
        self.voice_source = voice_source
        self.voice = None
        self.mic = None
        self.pointer_pause = pointer_pause
        self.pointer_armed = False
        self.feed = Feed(path / "live")
        self.ready = self.closed = False
        self.frame = None
        self.screen = None
        self.draft_timer = None
        self.editing = False
        self.history = []
        self.proposals = 0
        self.dispatched = {}
        self.physical = 0
        self.frames = self.cancelled = self.actions = 0
        self.local = self.acks = 0
        self.offline = False
        root.title("Jarvis | Escritorio de ensayo")
        root.configure(bg=BG, padx=18, pady=14)
        root.resizable(False, False)

        def label(parent, txt, fg=TEXT, sz=11, bold=False, **kwargs):
            return tk.Label(
                parent,
                text=txt,
                anchor="w",
                justify="left",
                bg=parent["bg"],
                fg=fg,
                font=("DejaVu Sans", sz, "bold" if bold else "normal"),
                **kwargs,
            )

        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", pady=(0, 12))
        label(header, "JARVIS   /   ESCRITORIO", MINT, 12, True).pack(side="left")
        label(
            header,
            "AISLADO     ·     "
            + (
                "MESA   /   EL TECLADO SIGUE AL PUNTERO"
                if program == "mesa"
                else program.upper()
            )
            + ("     ·     TERRA" if terra else "")
            + ("     ·     AIRSTICK" if voice_source else "     ·     SIN AUDIO"),
            MUTED,
            9,
        ).pack(side="right")
        layout = tk.Frame(root, bg=BG)
        layout.pack()
        self.view = tk.Canvas(
            layout, width=800, height=600, bg="#0b1119", highlightthickness=0
        )
        self.view.pack(side="left")
        # Bind only to the spectator canvas. There is no global input hook
        # and the operator never sends the pointer location to the guest.
        if pointer_pause:
            self.view.bind("<Motion>", self.pointer_stop)
            self.view.bind("<ButtonPress>", self.pointer_stop)
        self.view.create_text(
            400,
            300,
            text="Esperando la primera imagen…",
            fill=MUTED,
            font=("DejaVu Sans", 13),
        )
        self.photo = self.view.create_image(0, 0, anchor="nw")
        side = tk.Frame(layout, bg=CARD, width=286, height=600, padx=16, pady=16)
        side.pack(side="right", padx=(12, 0))
        side.pack_propagate(False)
        label(side, "SESIÓN", MINT, 9, True).pack(fill="x")
        self.state = label(side, "Preparando…", TEXT, 12, True, wraplength=248)
        self.state.pack(fill="x", pady=(6, 10))
        self.count = label(side, "Todavía sin cuadros", MUTED, 10)
        self.count.pack(fill="x")
        label(side, "ÚLTIMA ORDEN", MINT, 9, True).pack(fill="x", pady=(22, 5))
        self.goal = label(side, "Ninguna", TEXT, 11, wraplength=248)
        self.goal.pack(fill="x")
        label(side, "MODELO  /  ENTRADA REAL", MINT, 9, True).pack(
            fill="x", pady=(18, 5)
        )
        self.log = label(side, "", MUTED, 10, wraplength=248)
        self.log.pack(fill="x")
        label(
            side,
            "Solo texto y capturas del ensayo a OpenAI. Audio local.\n15 min o 48 decisiones."
            if terra
            else "Solo pantalla de ensayo.\nLos borradores pueden viajar\na tu Mac. Sin datos privados.",
            MUTED,
            9,
            wraplength=244,
        ).pack(side="bottom", fill="x")
        if voice_source:
            line = tk.Frame(root, bg=BG)
            line.pack(fill="x", pady=(8, 0))
            self.mic = tk.Button(
                line,
                text="Activar voz",
                command=self.toggle_voice,
                bg=MINT,
                fg=BG,
                relief="flat",
                padx=12,
                pady=6,
            )
            self.mic.pack(side="left")
            self.heard = label(line, "Micrófono apagado", MUTED, 11, wraplength=900)
            self.heard.pack(side="left", padx=12)
        controls = tk.Frame(root, bg=BG)
        controls.pack(fill="x", pady=(12, 0))
        self.value = tk.StringVar()
        self.entry = tk.Entry(
            controls,
            textvariable=self.value,
            font=("DejaVu Sans", 13),
            bg=CARD,
            fg=TEXT,
            insertbackground=MINT,
            relief="flat",
            highlightthickness=1,
            highlightcolor=MINT,
        )
        self.entry.pack(side="left", fill="both", expand=True)
        self.value.trace_add("write", self.edit)
        self.entry.bind("<Return>", self.commit)
        self.btn = tk.Button(
            controls,
            text="Enviar  ↵",
            command=self.commit,
            bg=MINT,
            fg=BG,
            padx=12,
            pady=8,
            relief="flat",
        )
        self.btn.pack(side="left", padx=(9, 0))
        self.halt = tk.Button(
            controls,
            text="Frenar  ·  Esc",
            command=self.halt_work,
            bg=WARN,
            fg=BG,
            padx=12,
            pady=8,
            relief="flat",
        )
        self.halt.pack(side="left", padx=(9, 0))
        root.bind("<Escape>", self.halt_work)
        self.toggle(False)
        label(
            root,
            ("Mover el mouse sobre la vista frena. " if pointer_pause else "")
            + (
                "Hablá para interrumpir. Pausa de 2,5 s para enviar. Esc frena. Cerrá para terminar."
                if voice_source
                else "Escribir interrumpe. Enter confirma. Esc frena. Cerrá para terminar. No copies instrucciones privadas."
            ),
            MUTED,
            9,
        ).pack(fill="x", pady=(8, 0))

    def toggle(self, on):
        self.ready = on
        if self.mic:
            self.mic["state"] = "normal" if on else "disabled"
        if not on:
            self.pointer_armed = False
        for w in (self.entry, self.btn, self.halt):
            w["state"] = "normal" if on else "disabled"
        if on:
            self.entry.focus_set()

    def stop_voice(self):
        if self.voice:
            self.voice.close()
            self.voice = None
            self.mic.configure(text="Activar voz", bg=MINT)
            self.heard.configure(text="Micrófono apagado", fg=MUTED)

    def toggle_voice(self):
        from desktop_voice import Voice

        if not self.ready or self.closed:
            return
        if self.voice:
            self.stop_voice()
            self.halt_work()
            return
        self.cancel_timer()
        self.voice = Voice(self.voice_source, lambda: self.send(revision("draft")))
        self.mic.configure(text="Apagar voz", bg=WARN)
        self.heard.configure(text="Cargando AirStick…", fg=MUTED)
        self.voice.worker.start()

    def poll_voice(self):
        v = self.voice
        while v and self.ready and not self.closed:
            try:
                kind, n, text = v.events.get_nowait()
            except queue.Empty:
                break
            if kind == "error":
                self.stop_voice()
                self.halt_work()
                self.heard.configure(text=text, fg=WARN)
                break
            if v.stop.is_set() or (n and (n != v.latest or n <= v.cancelled)):
                continue
            if kind == "ready":
                self.heard.configure(text="Escuchando", fg=MINT)
            elif kind == "speech":
                self.cancel_timer()
                self.editing = True
                self.pointer_armed = False
                self.state.configure(text="Pausa · te escucho", fg=WARN)
                self.heard.configure(text="Voz detectada…", fg=MINT)
            elif kind == "pause":
                self.state.configure(text=text, fg=MINT)
            elif kind == "preview":
                self.heard.configure(text="Escuchando · " + text[-110:], fg=TEXT)
            elif kind == "final":
                if not text:
                    self.state.configure(text="En espera", fg=MINT)
                    self.heard.configure(text="Sin texto · sigo escuchando", fg=MINT)
                elif v.dispatch(n, lambda t=text: self.send(revision("commit", t))):
                    self.editing = False
                    self.pointer_armed = self.pointer_pause
                    self.heard.configure(text="Escuchando · " + text[:110], fg=MINT)
                    self.state.configure(text="Enviada", fg=TEXT)

    def trace(self, txt):
        clean = txt.replace("\n", " ").replace("\r", " ")
        self.history = (
            self.history + [clean if len(clean) <= 31 else clean[:30] + "…"]
        )[-7:]
        self.log.configure(text="\n".join(self.history))

    def edit(self, *_):
        if not self.ready:
            return
        if self.voice:
            self.voice.cancel()
        # First character immediately revokes the old action. Later drafts
        # are coalesced, never turned into committed requests on a timer.
        if not self.editing:
            self.pause()
        else:
            self.cancel_timer()
            self.draft_timer = self.root.after(125, self.push_draft)

    def cancel_timer(self):
        if self.draft_timer:
            self.root.after_cancel(self.draft_timer)
            self.draft_timer = None

    def push_draft(self):
        self.draft_timer = None
        if self.ready and self.editing:
            # Withdraw immediately. In a paid console do not send a changing
            # hypothesis for speculative generation while the user types.
            self.send(revision("draft", "" if self.terra else self.value.get()[:2048]))

    def pause(self, *_):
        if not self.ready:
            return
        self.pointer_armed = False
        self.editing = True
        self.cancel_timer()
        self.push_draft()
        self.state.configure(text="Pausa · editando", fg=WARN)

    def halt_work(self, *_):
        self.pointer_armed = False
        if self.voice:
            self.voice.cancel()
            self.heard.configure(text="Frenado · sigo escuchando", fg=MINT)
        if self.ready:
            self.editing = True
            self.cancel_timer()
            # Retain local text for a possible explicit re-submit only.
            self.send(revision("draft"))
            self.state.configure(text="Frenado · sin borrador activo", fg=WARN)
        return "break"

    def pointer_stop(self, *_):
        if self.pointer_armed and self.ready and not self.closed:
            self.halt_work()
            self.state.configure(text="Pausa por puntero · Enter para enviar", fg=WARN)
            self.trace("Puntero · orden retirada")
        return "break"

    def commit(self, *_):
        if not self.ready:
            return
        if self.voice:
            self.voice.cancel()
        raw = self.value.get()
        if not raw.strip() or len(raw) > 2048:
            self.halt_work()
            self.state.configure(text="Escribí entre 1 y 2048 caracteres", fg=WARN)
            return
        self.cancel_timer()
        self.editing = False
        self.pointer_armed = self.pointer_pause
        self.send(revision("commit", raw))
        self.entry.selection_range(0, "end")
        self.state.configure(text="Enviada", fg=TEXT)

    def refresh(self):
        self.poll_voice()
        newest = self.frame
        for _, event, p in self.feed.read():
            if event in ("frame", "local_frame"):
                newest = p["sha"]
                self.frames += 1
                self.local += int(event == "local_frame")
                if not self.ready and not self.closed:
                    self.toggle(True)
                    self.state.configure(text="Esperando tu orden", fg=MINT)
            elif event == "input" and p["kind"] == "commit":
                self.goal.configure(
                    text=p["text"][:137] + ("…" if len(p["text"]) > 137 else "")
                )
            elif event == "ask" and not self.editing:
                self.state.configure(text="Procesando la pantalla", fg=MINT)
            elif event == "seen":
                self.acks += 1
            elif event == "prime":
                self.trace("Borrador · solo lectura")
            elif event == "stalled":
                self.offline = True
                self.trace("Enlace en pausa")
            elif event == "resumed":
                self.offline = False
                self.trace("Recibió una imagen nueva")
                self.state.configure(text="Enlace recuperado", fg=MINT)
            elif event == "revision" and p.get("reason") == "scene":
                self.trace("Cambió la pantalla")
            elif event == "first" and not self.editing:
                self.state.configure(text="Generando propuesta", fg=MINT)
            elif event == "result":
                if p["reason"] == "stop":
                    self.proposals += 1
                    self.trace("Modelo · " + (p.get("text") or "sin texto"))
                elif p["reason"] == "prepared":
                    self.trace("Borrador · sin acción")
                else:
                    self.trace("Sin entrada · " + p["reason"])
            elif event == "execute":
                self.dispatched[p["id"]] = p["op"]
            elif event == "executed":
                self.actions += 1
                op = self.dispatched.pop(p["id"], None)
                if p["physical_events"]:
                    self.physical += 1
                    self.trace("Enviado · " + (op or "entrada"))
            elif event in ("discard", "interrupted", "superseded"):
                self.cancelled += 1
                if event == "interrupted":
                    op = self.dispatched.pop(p["id"], None)
                    if p["physical_events"]:
                        self.physical += 1
                    self.trace(
                        (
                            "Corte · 1 carácter"
                            if p["characters_sent"] == 1
                            else f"Corte · {p['characters_sent']} caracteres"
                        )
                        if op == "TYPE"
                        else "↳ Interrumpida"
                    )
                else:
                    self.trace("↳ Retirada")
            elif event == "idle" and not self.editing:
                state = "En espera · " + p["reason"]
                if "observe" in p:
                    state = "Observando · Esc frena"
                elif self.terra:
                    state = {
                        "done": "En espera · otra orden",
                        "invalid": "Respuesta no válida · otra orden",
                        "unfinished": "Respuesta incompleta · otra orden",
                    }.get(p["reason"], state)
                if p["reason"] == "scene-cut":
                    state = "Cambió la vista · nueva orden"
                self.state.configure(text=state, fg=MINT)
            elif event == "wake":
                self.trace("Cambio visual · revisando")
        if newest and self.frame != newest:
            self.frame = newest
            self.screen = tk.PhotoImage(data=self.feed.image(self.frame), format="png")
            self.view.itemconfigure(self.photo, image=self.screen)
        if self.offline:
            self.state.configure(text="Pausa · sin señal reciente", fg=WARN)
        self.count.configure(
            text=f"{self.frames} cuadros · {self.acks} recibidos\n{self.proposals} propuestas · {self.physical} con envío"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=sorted([*PROGRAMS, "mesa"]))
    parser.add_argument("host")
    parser.add_argument("peer")
    parser.add_argument("--evidence", type=Path)
    parser.add_argument(
        "--voice-source",
        type=Path,
        help="Installed local AirStick audio helper directory; microphone starts off",
    )
    parser.add_argument(
        "--terra-port", type=int, help="Attach to a local Terra visual runner"
    )
    parser.add_argument(
        "--pointer-pause",
        action="store_true",
        help="Moving over the preview withdraws the current order until a new explicit submission. No pointer control of the guest.",
    )
    parser.add_argument(
        "--standing",
        action="store_true",
        help="Reconsider the confirmed goal after a sustained screen change. Esc disarms.",
    )
    parser.add_argument(
        "--pulse",
        action="store_true",
        help="With --standing: reconsider on the first changed frame, including transients.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Supersede pending proposals after a visible change.",
    )
    parser.add_argument(
        "--typing-watch",
        action="store_true",
        help="Enable --watch and pause typing upon a large visual discontinuity. Not a focus check.",
    )
    parser.add_argument(
        "--observer",
        choices=("detail", "cycle", "both", "stripe"),
        help="Enable the optional small-shape detector, visual recurrence monitor, or both. Recurrence requires native MLX revisions.",
    )
    parser.add_argument(
        "--renew-draft",
        action="store_true",
        help="For reserve adapters only: retry a withdrawn preview once after the framebuffer settles. Requires Enter for execution.",
    )
    args = parser.parse_args()
    if args.terra_port is not None and (
        not 0 < args.terra_port < 65536
        or args.host != "127.0.0.1"
        or args.peer != "127.0.0.1"
    ):
        parser.error("Terra requires loopback and a valid local port")
    if args.pulse and not args.standing:
        parser.error("--pulse requires --standing")
    if args.terra_port and args.renew_draft:
        parser.error("Terra console does not send uncommitted drafts")
    while session(args):
        pass


def session(args):
    restart = False
    with contextlib.ExitStack() as stack:
        root = tk.Tk()
        stack.callback(root.destroy)
        path = (
            args.evidence
            or Path(stack.enter_context(tempfile.TemporaryDirectory())) / "trial"
        )
        pane = Panel(
            root,
            args.program,
            path,
            lambda line: write(line),
            pointer_pause=args.pointer_pause,
            voice_source=args.voice_source,
            terra=args.terra_port is not None,
        )
        worker = stack.enter_context(
            subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    str(Path(__file__).with_name("desktop_run.py")),
                    str(path),
                    args.host,
                    args.peer,
                    "800",
                    "48",
                    *(["--renew-draft"] if args.renew_draft else []),
                    *(
                        ["--typing-watch"]
                        if args.typing_watch
                        else ["--watch"]
                        if args.watch
                        or args.standing
                        or args.renew_draft
                        or args.program == "mesa"
                        else []
                    ),
                    *(["--observer", args.observer] if args.observer else []),
                    "pulse" if args.pulse else "standing" if args.standing else "live",
                    args.program,
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                bufsize=1,
            )
        )
        notices = queue.Queue()

        def monitor():
            for line in worker.stdout:
                notices.put(line.rstrip())

        threading.Thread(target=monitor, daemon=True).start()

        lock = threading.Lock()

        def write(line):
            with lock, contextlib.suppress(BrokenPipeError):
                if worker.poll() is None and not worker.stdin.closed:
                    worker.stdin.write(line)
                    worker.stdin.flush()

        def finish():
            if pane.closed:
                return
            pane.closed = True
            voice = pane.voice
            pane.stop_voice()
            pane.cancel_timer()
            pane.toggle(False)
            if pane.frames:
                write(revision("stop"))
            elif worker.poll() is None:
                worker.terminate()
            if voice:
                voice.worker.join(2)

        peer = None

        def cleanup():
            finish()
            for process, timeout in ((worker, 8), (peer, 3)):
                if process is None:
                    continue
                try:
                    process.wait(timeout)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    try:
                        process.wait(4)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()

        stack.callback(cleanup)
        root.protocol("WM_DELETE_WINDOW", root.quit)

        def again():
            nonlocal restart
            restart = True
            root.quit()

        def tick():
            nonlocal peer
            while not notices.empty():
                line = notices.get()
                if line.isdigit() and peer is None:
                    print(line, flush=True)
                    if args.terra_port is None:
                        pane.state.configure(text=f"Conectá la Mac al puerto {line}")
                    else:
                        pane.state.configure(text="Conectando Terra…")
                        peer = subprocess.Popen(
                            [
                                sys.executable,
                                "-B",
                                str(Path(__file__).with_name("desktop_node.py")),
                                "--terra",
                                line,
                                str(args.terra_port),
                                "reserve-dialogue",
                            ],
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                        )
            if peer is not None and peer.poll() not in (None, 0) and not pane.frames:
                finish()
            pane.refresh()
            if worker.poll() is None:
                root.after(65, tick)
            else:
                finish()
                pane.state.configure(
                    text="Sesión cerrada"
                    if worker.returncode == 0
                    else "Sesión desconectada",
                    fg=WARN,
                )
                if args.terra_port and args.evidence is None:
                    pane.btn.configure(
                        text="Nuevo ensayo", state="normal", command=again
                    )

        tick()
        root.mainloop()
    return restart


if __name__ == "__main__":
    main()
