"""Transient GNOME portal session. No remote desktop server or stored grant."""

import contextlib
import os
import threading
import time
import uuid

import gi

gi.require_version("Gst", "1.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gst
from PIL import Image

BUS = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
RD = "org.freedesktop.portal.RemoteDesktop"
SC = "org.freedesktop.portal.ScreenCast"
V = GLib.Variant
SIZE = (800, 600)


def stream(info):
    if info.get("devices", 0) & 3 != 3:
        raise PermissionError("Falta mouse o teclado")
    (item,) = info["streams"]
    node, props = item
    if props.get("source_type") != 1:
        raise PermissionError("Elegí un solo monitor")
    w, h = props["size"]
    if not (0 < w <= 16384 and 0 < h <= 16384 and node > 0):
        raise ValueError("Monitor inválido")
    return node, (w, h)


class Portal:
    def __init__(self, stop):
        self.stop = stop
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.session = self.pipeline = self.fd = self.sub = None
        self.pending = None

    def call(self, iface, method, sig, args, path=PATH):
        return self.bus.call_sync(
            BUS,
            path,
            iface,
            method,
            V(sig, args),
            None,
            Gio.DBusCallFlags.NONE,
            5000,
            None,
        ).unpack()

    def request(self, iface, method, sig, *args, **options):
        token = "jarvis" + uuid.uuid4().hex
        who = self.bus.get_unique_name()[1:].replace(".", "_")
        path = f"{PATH}/request/{who}/{token}"
        done = threading.Event()
        answer = []

        def response(bus, sender, obj, interface, name, params):
            answer.extend(params.unpack())
            done.set()

        sub = self.bus.signal_subscribe(
            BUS,
            "org.freedesktop.portal.Request",
            "Response",
            path,
            None,
            Gio.DBusSignalFlags.NONE,
            response,
        )
        try:
            if self.stop.is_set():
                raise InterruptedError
            options["handle_token"] = V("s", token)
            self.pending = path
            if self.call(iface, method, sig, (*args, options)) != (path,):
                raise RuntimeError("Portal inesperado")
            deadline = time.monotonic() + 90
            while not done.wait(0.05):
                if self.stop.is_set() or time.monotonic() > deadline:
                    raise InterruptedError
            self.pending = None
            code, info = answer
            if code or self.stop.is_set():
                raise InterruptedError
            return info
        finally:
            self.bus.signal_unsubscribe(sub)

    def open(self):
        Gst.init(None)
        self.session = self.request(
            RD,
            "CreateSession",
            "(a{sv})",
            session_handle_token=V("s", "jarvis" + uuid.uuid4().hex),
        )["session_handle"]
        self.sub = self.bus.signal_subscribe(
            BUS,
            "org.freedesktop.portal.Session",
            "Closed",
            self.session,
            None,
            Gio.DBusSignalFlags.NONE,
            lambda *_: self.stop.set(),
        )
        self.request(RD, "SelectDevices", "(oa{sv})", self.session, types=V("u", 3))
        self.request(
            SC,
            "SelectSources",
            "(oa{sv})",
            self.session,
            types=V("u", 1),
            multiple=V("b", False),
            cursor_mode=V("u", 2),
        )
        self.node, self.size = stream(
            self.request(RD, "Start", "(osa{sv})", self.session, "")
        )
        reply, fds = self.bus.call_with_unix_fd_list_sync(
            BUS,
            PATH,
            SC,
            "OpenPipeWireRemote",
            V("(oa{sv})", (self.session, {})),
            None,
            Gio.DBusCallFlags.NONE,
            5000,
            None,
            None,
        )
        self.fd = fds.get(reply.unpack()[0])
        self.pipeline = Gst.parse_launch(
            f"pipewiresrc fd={self.fd} path={self.node} keepalive-time=150 ! "
            "queue leaky=downstream max-size-buffers=1 ! videoconvert ! videoscale add-borders=false ! "
            "video/x-raw,format=RGB,width=800,height=600,pixel-aspect-ratio=1/1 ! "
            "appsink name=frames max-buffers=1 drop=true sync=false"
        )
        self.sink = self.pipeline.get_by_name("frames")
        if self.pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise RuntimeError("PipeWire")
        self.frame()

    def frame(self):
        deadline = time.monotonic() + 5
        while not self.stop.is_set():
            if self.pipeline.get_bus().pop_filtered(
                Gst.MessageType.ERROR | Gst.MessageType.EOS
            ):
                raise RuntimeError("Captura interrumpida")
            sample = self.sink.emit("try-pull-sample", 100 * Gst.MSECOND)
            if sample:
                buf = sample.get_buffer()
                return Image.frombytes("RGB", SIZE, buf.extract_dup(0, buf.get_size()))
            if time.monotonic() > deadline:
                raise TimeoutError("No hay imagen")
        raise InterruptedError

    def notify(self, kind, sig, *args):
        self.call(RD, "Notify" + kind, "(oa{sv}" + sig + ")", (self.session, {}, *args))

    def close(self):
        if self.sub:
            self.bus.signal_unsubscribe(self.sub)
        for path, kind in [(self.pending, "Request"), (self.session, "Session")]:
            if path:
                with contextlib.suppress(GLib.Error):
                    self.call("org.freedesktop.portal." + kind, "Close", "()", (), path)
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
        if self.fd is not None:
            with contextlib.suppress(OSError):
                os.close(self.fd)


def perform(port, action, permit):
    def check():
        if port.stop.is_set() or not permit():
            raise InterruptedError

    def emit(*args):
        if not permit.emit(lambda: port.notify(*args)):
            raise InterruptedError

    def move(x, y):
        check()
        w, h = port.size
        emit(
            "PointerMotionAbsolute",
            "udd",
            port.node,
            (x + 0.5) * w / 800,
            (y + 0.5) * h / 600,
        )

    @contextlib.contextmanager
    def press(kind, code):
        check()
        emit(kind, "iu", code, 1)
        try:
            yield
        finally:
            port.notify(kind, "iu", code, 0)

    op, a = action.op, action.args
    check()
    if op in ("CLICK", "RIGHT", "DOUBLE", "MOVE", "DRAG"):
        move(*a[:2])
        if op == "MOVE":
            return
        for i in range(2 if op == "DOUBLE" else 1):
            if i:
                time.sleep(0.065)
            with press("PointerButton", 273 if op == "RIGHT" else 272):
                if op == "DRAG":
                    for n in range(1, 21):
                        move(*(a[j] + (a[j + 2] - a[j]) * n / 20 for j in range(2)))
                        time.sleep(0.012)
    elif op == "SCROLL":
        emit("PointerAxisDiscrete", "ui", 0, a[0])
    elif op in ("KEY", "TYPE"):
        if op == "KEY":
            codes = [Gdk.keyval_from_name(k) for k in a]
            if any(k in (0, 0xFFFFFF) for k in codes):
                raise ValueError
            chords = [codes]
        else:
            chords = [[ord(c)] for c in a[0]]
        for chord in chords:
            with contextlib.ExitStack() as stack:
                for key in chord:
                    stack.enter_context(press("KeyboardKeysym", key))
            if op == "TYPE":
                permit.characters += 1
            time.sleep(0.018)
    elif op != "WAIT":
        raise ValueError
