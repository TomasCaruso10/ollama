"""Continuous voice and real GNOME monitor on the fork's existing Terra bridge."""

import contextlib
import hashlib
import io
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk
from PIL import ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from desktop_actions import Action, parse
from desktop_dialogue import Dialogue
from desktop_input import Permit, TextInput
from desktop_reserve import ReserveBridge
from desktop_session import VisualSession
from desktop_voice import Voice
from desktop_wayland import SIZE, Portal, perform
from desktop_wire import FrameCodec

ROOT = HERE.parents[1]
LEDGER = ROOT / "build/lab/practice/_terra_budget"
RUNNER = ROOT / "build/ollama-visual"


@contextlib.contextmanager
def runner(reference):
    if not (LEDGER / ".lock").is_file() or not reference.startswith("op://"):
        raise ValueError("missing ledger or reference")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    key = (
        subprocess.run(
            [str(Path.home() / ".local/bin/jarvis-op"), "read", reference],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=12,
            check=True,
        )
        .stdout.decode()
        .strip()
    )
    if not key:
        raise ValueError("no key")
    proc = subprocess.Popen(
        [
            str(RUNNER),
            "runner",
            "--vision-provider",
            "terra",
            "--vision-ledger",
            str(LEDGER),
            "--port",
            str(port),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=dict(os.environ, OPENAI_API_KEY=key),
        cwd=ROOT,
    )
    del key
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError("runner exited")
            try:
                with socket.create_connection(("127.0.0.1", port), 0.1):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            raise TimeoutError
        yield port
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


class NativeSession(VisualSession):
    def send(self, op, **data):
        if op in ("next", "stage", "commit"):
            turn = data["payload"]
            data["payload"] = turn | {
                "system": turn["system"]
                + "\nReal GNOME desktop. Mouse movement does not focus a window. "
                "Use KEY SUPER to open Activities to launch an application if needed, "
                "then TYPE its name, then KEY ENTER. Verify focus before typing. "
                "TYPE accepts 1 to 96 printable ASCII characters. "
                "Ctrl+Shift+F12 is reserved for the human. "
                "If the target cannot be identified, respond STOP instead of guessing."
            }
        super().send(op, **data)


class LocalWire:
    """Same frame/ask/cancel protocol, in process; never write screen data."""

    def __init__(self):
        self.incoming = queue.Queue(64)
        self.outgoing = queue.Queue(256)
        self.failed = threading.Event()
        self.pending = set()
        self.seen = 0

    def submit(self, event, **data):
        if event == "ask":
            self.pending.add(data["id"])
        self.incoming.put_nowait(dict(event=event, **data))

    def receive(self, timeout=0):
        msg = self.outgoing.get(timeout=timeout)
        if msg["event"] == "seen":
            self.seen = msg["idx"]
        elif msg["event"] == "result":
            self.pending.discard(msg["id"])
        return msg

    def finish(self, last):
        if self.failed.is_set():
            return
        try:
            for ticket in self.pending.copy():
                self.submit("cancel", id=ticket)
            deadline = time.monotonic() + 2
            while self.pending or self.seen < last:
                self.receive(max(0, deadline - time.monotonic()))
            self.submit("end")
        except (queue.Empty, queue.Full):
            with contextlib.suppress(queue.Full):
                self.incoming.put_nowait(None)

    def events(self):
        while (p := self.incoming.get()) is not None:
            yield p

    def send(self, event, **data):
        self.outgoing.put_nowait(dict(event=event, **data))

    def serve(self, link):
        try:
            ReserveBridge(self, link, None, effort="none", chronological=True).serve()
        except Exception:  # noqa: BLE001 - never log model or desktop data
            self.failed.set()


def action(raw):
    if raw.upper() in ("KEY SUPER", "KEY SUPER_L"):
        return Action("KEY", ("Super_L",))
    result = parse(raw, SIZE)
    if result.op == "KEY" and set(result.args) == {"Control_L", "Shift_L", "F12"}:
        raise ValueError("reserved chord")
    return result


def changed(a, b):
    diff = ImageChops.difference(a, b).convert("L")
    return sum(diff.histogram()[38:]) > 2400


class Desktop:
    def __init__(self, port, wire, status):
        self.port, self.wire, self.status = port, wire, status
        self.channel = TextInput()
        self.codec = FrameCodec()
        self.history = Dialogue()
        self.past = []
        self.partial = []
        self.idx = self.ticket = 0
        self.active = self.order = None
        self.next_at = 0
        self.lapses = self.decisions = 0

    def live(self):
        return not self.port.stop.is_set() and not self.wire.failed.is_set()

    def interrupt(self):
        self.channel.submit("draft")

    def updates(self, now):
        for rev in self.channel.changes():
            if self.active:
                self.wire.submit("cancel", id=self.ticket)
                self.active = None
            self.order = rev if rev.kind == "commit" else None
            self.next_at = now + 1.15
            self.lapses = self.decisions = 0

    def pause(self, msg):
        self.order = None
        self.status(msg)

    def frame(self, image):
        self.updates(time.monotonic())
        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=90)
        data = buf.getvalue()
        self.idx += 1
        digest = hashlib.sha256(data).hexdigest()
        self.wire.submit("frame", idx=self.idx, sha=digest, **self.codec.pack(data))
        while True:
            try:
                msg = self.wire.receive()
            except queue.Empty:
                break
            if msg["event"] == "result" and self.active and msg["id"] == self.ticket:
                self.accept(msg, image)
        if not self.order or self.active or time.monotonic() < self.next_at:
            return
        if not self.live() or not self.channel.current(self.order.seq):
            return
        if self.decisions >= 48:
            self.pause("Puse en pausa la tarea tras 48 decisiones. Sigo escuchando.")
            return
        self.decisions += 1
        self.ticket += 1
        self.active = (self.idx, digest, image)
        self.wire.submit(
            "ask",
            idx=self.idx,
            id=self.ticket,
            seq=self.order.seq,
            goal=self.order.text,
            size=SIZE,
            past=self.past.copy(),
            partial=self.partial.copy(),
            turns=self.history.earlier(self.order.seq),
        )

    def accept(self, msg, image):
        idx, digest, original = self.active
        self.active = None
        permit = Permit(self.channel, self.order.seq, self.live)
        if not permit():
            return
        if msg["idx"] != idx or msg["sha"] != digest or msg["reason"] != "stop":
            self.pause("Respuesta incompleta. Sigo escuchando.")
            return
        raw = msg["text"]
        try:
            act = action(raw)
        except (ValueError, AttributeError):
            self.pause("Terra no encontró cómo seguir. Sigo escuchando.")
            return
        if changed(original, image):
            self.lapses += 1
            self.next_at = time.monotonic() + 0.35
            if self.lapses >= 3:
                self.pause("Cambió la pantalla. Sigo escuchando.")
            return
        self.lapses = 0
        if act.op == "DONE":
            self.past.append("DONE")
            self.history.close(
                self.order.seq, self.order.text, self.ticket, len(self.past)
            )
            self.order = None
            self.status("Escuchando…")
            return
        try:
            perform(self.port, act, permit)
        except InterruptedError:
            if permit.count:
                part = {"after": len(self.past), "op": act.op, "events": permit.count}
                if act.op == "TYPE":
                    part["sent"] = act.args[0][: permit.characters]
                self.partial.append(part)
            return
        self.past.append(raw)
        self.next_at = time.monotonic() + 0.55

    def voice_event(self, voice, event):
        kind, n, text = event
        if kind == "error":
            raise AudioFailure(text)
        if kind == "ready":
            self.status("Escuchando…")
        elif n == voice.latest and n > voice.cancelled:
            if kind == "speech":
                self.status("Te escucho…")
            elif kind == "preview":
                self.status(text)
            elif kind == "final":
                if text.strip() and len(text) <= 2048:

                    def commit():
                        self.status(text, True)
                        self.channel.submit("commit", text)

                    voice.dispatch(n, commit)
                else:
                    self.status("Escuchando…")

    def run(self, voice):
        while self.live():
            start = time.monotonic()
            while not voice.events.empty():
                self.voice_event(voice, voice.events.get_nowait())
            if voice.stop.is_set() and voice.events.empty():
                raise AudioFailure("Se cortó el micrófono")
            image = self.port.frame()
            if self.live():
                self.frame(image)
            self.port.stop.wait(max(0, 0.1 + start - time.monotonic()))
        if self.wire.failed.is_set():
            raise RuntimeError("bridge ended")


class AudioFailure(Exception):
    pass


def control(port, source, connection, status):
    wire = LocalWire()
    link = NativeSession(connection, endpoint="converse", provider="terra")
    bridge = threading.Thread(target=wire.serve, args=(link,), daemon=True)
    desktop = Desktop(port, wire, status)
    voice = Voice(source, desktop.interrupt)
    bridge.start()
    voice.worker.start()
    try:
        desktop.run(voice)
    finally:
        voice.close()
        desktop.channel.stop()
        wire.finish(desktop.idx)
        bridge.join(1)
        voice.worker.join(2)


class App(Gtk.Application):
    def __init__(self, source, reference):
        super().__init__(application_id="io.jarvis.TerraDesktop")
        self.source = source
        self.reference = reference
        self.stop = threading.Event()
        self.thread = None
        self.timer = None

    def do_activate(self):
        if self.thread:
            self.stop.set()
            self.banner.hide()
            if not self.thread.is_alive():
                self.quit()
            return
        self.hold()
        self.banner = Gtk.Window()
        self.banner.set_decorated(False)
        self.banner.set_keep_above(True)
        self.banner.set_title("Terra · Ctrl+Shift+F12")
        self.banner.set_accept_focus(False)
        self.banner.set_focus_on_map(False)
        self.banner.set_border_width(10)
        self.label = Gtk.Label()
        self.label.set_max_width_chars(45)
        self.label.set_line_wrap(True)
        self.banner.add(self.label)
        self.thread = threading.Thread(target=self.session, daemon=True)
        self.thread.start()

    def show(self, text, final=False):
        if self.stop.is_set():
            return
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.label.set_text(text)
        self.banner.show_all()

        def hide():
            self.banner.hide()
            self.timer = None
            return False

        self.timer = GLib.timeout_add(900 if final else 2800, hide)

    def status(self, text, final=False):
        GLib.idle_add(self.show, text, final)

    def finish(self, error):
        if self.stop.is_set() or not error:
            self.quit()
        else:
            self.show(error)
            GLib.timeout_add_seconds(3, self.quit)

    def session(self):
        error = "No pude conectar con GNOME"
        try:
            with contextlib.closing(Portal(self.stop)) as port:
                error = "GNOME no entregó la imagen del monitor"
                port.open()
                if self.stop.is_set():
                    return
                self.status("Iniciando Terra y AirStick…")
                error = "No pude iniciar Terra. Revisá la clave y el runner."
                with runner(self.reference) as connection:
                    if self.stop.is_set():
                        return
                    error = "Se cortó la sesión. Revisá la conexión y el presupuesto de Terra."
                    control(port, self.source, connection, self.status)
                    error = None
        except InterruptedError:
            error = None
        except PermissionError:
            error = "Activá Permitir interacción remota al compartir el monitor."
        except AudioFailure as exc:
            error = str(exc)
        except Exception:  # noqa: BLE001, S110 - don't leak sensitive inputs
            pass
        finally:
            GLib.idle_add(self.finish, error)


if __name__ == "__main__":
    os.environ.pop("OPENAI_API_KEY", None)
    sys.exit(App(*sys.argv[1:]).run([sys.argv[0]]))
