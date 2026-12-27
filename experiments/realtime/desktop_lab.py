"""Ubuntu only. Fresh disposable application namespace and private X server."""

import contextlib
import os
import secrets
import subprocess as sp
import tempfile
import time
from pathlib import Path

from PIL import Image
from Xlib import X, display, error

PROGRAMS = {
    "calc": ["gnome-calculator"],
    "text": ["gnome-text-editor", "--standalone", "/home/lab/work/note.txt"],
    "files": ["nautilus", "--new-window", "/home/lab/work"],
    "sheet": [
        "libreoffice",
        "--norestore",
        "--nologo",
        "--nofirststartwizard",
        "--calc",
    ],
}
# Fixed documents from the isolated lab. No caller-supplied launch commands;
# these fixtures are not available as blank programs in the live console.
DOCUMENTS = {
    "booklet": ["papers", "/home/lab/work/Fichas.pdf"],
    "bundle": ["file-roller", "/home/lab/work/Lote.zip"],
}
SIZE = (800, 600)


def shutdown(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(5)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()


def namespace(home, name, auth, sock, program, *, companion=False, dual=False):
    # Only synthetic data and the dedicated display socket cross into the guest.
    etc = auth.parent
    (etc / "passwd").write_text(
        f"lab:x:{os.getuid()}:{os.getgid()}:Lab:/home/lab:/bin/sh\n"
    )
    (etc / "group").write_text(f"lab:x:{os.getgid()}:\n")
    (etc / "machine-id").write_text(secrets.token_hex(16) + "\n")
    paths = [
        "/usr",
        "/etc/fonts",
        "/etc/ld.so.cache",
        "/etc/alternatives",
        "/etc/dbus-1",
        "/etc/libreoffice",
        "/var/cache/fontconfig",
    ]
    cmd = ["bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--clearenv"]
    for key in ("passwd", "group", "machine-id"):
        cmd.extend(["--ro-bind", str(etc / key), "/etc/" + key])
    for path in paths:
        if Path(path).exists():
            cmd.extend(["--ro-bind", path, path])
    for path in ("lib", "lib64", "bin", "sbin"):
        cmd.extend(["--symlink", f"usr/{path}", f"/{path}"])
    cmd.extend(
        [
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--tmpfs",
            "/tmp",
            "--tmpfs",
            "/run",
            "--dir",
            "/run/user",
            "--bind",
            str(home),
            "/home/lab",
            "--chdir",
            "/home/lab/work",
            "--ro-bind",
            str(auth),
            "/home/lab/.Xauthority",
            "--bind",
            str(sock.parent),
            "/tmp/.X11-unix",
        ]
    )
    env = {
        "HOME": "/home/lab",
        "USER": "lab",
        "LOGNAME": "lab",
        "PATH": "/usr/bin:/bin",
        "LANG": "en_US.UTF-8",
        "DISPLAY": name,
        "XAUTHORITY": "/home/lab/.Xauthority",
        "XDG_RUNTIME_DIR": "/run/user",
        "GDK_BACKEND": "x11",
        "GSK_RENDERER": "cairo",
        "GSETTINGS_BACKEND": "memory",
        "NO_AT_BRIDGE": "1",
        "GTK_A11Y": "none",
        "LIBGL_ALWAYS_SOFTWARE": "1",
        "SAL_USE_VCLPLUGIN": "gtk3",
    }
    for k, v in env.items():
        cmd.extend(["--setenv", k, v])
    if program == "counter" and companion and not dual:
        # Launch two ordinary programs and the usual independent companion.
        # Fixed arguments only. No input injection or control of documents.
        launch = [
            "/bin/sh",
            "-ec",
            'gnome-calculator & exec "$@"',
            "counter",
            *PROGRAMS["files"],
        ]
    elif program in DOCUMENTS:
        launch = DOCUMENTS[program]
    else:
        launch = PROGRAMS[program]
    if companion:
        # Plain processes sharing the guest bus. No document control,
        # selection, keystrokes or application calls in the launcher.
        extra = (
            "gnome-text-editor --standalone /home/lab/Informe.txt & sleep 1.15; "
            if dual
            else ""
        )
        launch = [
            "/bin/sh",
            "-ec",
            extra
            + 'gnome-text-editor --standalone /home/lab/Referencia.txt & sleep 1.15; exec "$@"',
            "pair",
            *launch,
        ]
    # The application is not the desktop. Closing the foreground window
    # cleanly must not kill Xvfb and every other window before capture and
    # drain. The keeper remains inside the same throwaway PID namespace;
    # an abnormal process exit is still an error. The context manager
    # tears down the whole guest; the sleep is an additional upper bound.
    launch = ["/bin/sh", "-ec", '"$@"; exec sleep 1800', "lifetime", *launch]
    return cmd + [
        "/bin/sh",
        "-ec",
        (
            'Xvfb "$DISPLAY" -extension GLX -auth "$XAUTHORITY" -nolisten tcp -screen 0 800x600x24 -noreset & '
            'for i in $(seq 1 100); do if xwininfo -root >/dev/null 2>&1; then exec dbus-run-session -- "$@"; fi; sleep .05; done; exit 1'
        ),
        "lab",
        *launch,
    ]


class Screen:
    def __init__(self, d):
        self.d = d
        self.root = d.screen().root
        if not d.has_extension("XTEST") or self.root.get_geometry().width != SIZE[0]:
            raise RuntimeError("not the lab X server")

    def image(self):
        raw = self.root.get_image(0, 0, *SIZE, X.ZPixmap, 0xFFFFFFFF)
        return Image.frombytes("RGB", SIZE, raw.data, "raw", "BGRX")

    def setup(self, *, companion=False, dual=False):
        # One-time window placement; never exposed to the decision loop.
        windows = []
        for w in self.root.query_tree().children:
            try:
                g = w.get_geometry()
                if (
                    w.get_attributes().map_state == X.IsViewable
                    and g.width > 160
                    and g.height > 100
                ):
                    windows.append(w)
            except error.BadWindow:  # disappearing splash window
                pass
        if len(windows) < 1 + int(companion) + int(dual):
            return False
        inset = 0
        if companion:
            if dual:
                other = [w for w in windows if "Informe.txt" in (w.get_wm_name() or "")]
                if len(other) != 1:
                    return False
                windows.remove(other[0])
            front = [w for w in windows if "Referencia.txt" in (w.get_wm_name() or "")]
            if len(front) != 1:
                return False
            windows.remove(front[0])
            inset = 206
            front[0].configure(
                x=0, y=0, width=SIZE[0], height=SIZE[1], stack_mode=X.Below
            )
            if dual:
                other[0].configure(
                    x=0, y=0, width=SIZE[0], height=SIZE[1], stack_mode=X.Below
                )
                self.pages = (front[0], other[0])
                self.target = windows[-1]
        w = windows[-1]
        w.configure(x=inset, y=0, width=SIZE[0] - inset, height=SIZE[1])
        w.set_input_focus(X.RevertToParent, X.CurrentTime)
        self.d.sync()
        return True

    def show_reference(self, page):
        """Change the external stimulus only. No focus or target adjustment."""
        self.pages[page].configure(sibling=self.target, stack_mode=X.Below)
        self.d.sync()


@contextlib.contextmanager
def guest(root, program, files, *, reference=None):
    root = Path(root).resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    home = root / "home"
    work = home / "work"
    work.mkdir(mode=0o700, parents=True)
    dual = isinstance(reference, tuple)
    if dual:
        first, second = reference
        (home / "Referencia.txt").write_text(first)
        (home / "Informe.txt").write_text(second)
    elif reference is not None:
        (home / "Referencia.txt").write_text(reference)
    for key, val in files.items():
        if not key or key in (".", "..") or Path(key).name != key:
            raise ValueError("unsafe fixture")
        if isinstance(val, dict):
            folder = work / key
            folder.mkdir()
            for child, content in val.items():
                if not child or child in (".", "..") or Path(child).name != child:
                    raise ValueError("unsafe nested fixture")
                (folder / child).write_text(content)
        elif isinstance(val, bytes):
            (work / key).write_bytes(val)
        else:
            (work / key).write_text(val)
    with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
        auth = Path(tmp) / "auth"
        auth.touch(mode=0o600)
        for _ in range(32):
            number = secrets.randbelow(29000) + 1000
            name = f":{number}"
            sock = Path(f"/tmp/.X11-unix/X{number}")
            if not os.path.lexists(sock) and not Path(f"/tmp/.X{number}-lock").exists():
                break
        else:
            raise RuntimeError("no free display")
        sp.run(
            ["xauth", "-f", str(auth), "add", name, ".", secrets.token_hex(16)],
            check=True,
        )
        log = stack.enter_context((root / "guest.log").open("xb"))
        internal = Path(tmp) / "display" / sock.name
        internal.parent.mkdir(mode=0o700)
        app = sp.Popen(
            namespace(
                home,
                name,
                auth,
                internal,
                program,
                companion=reference is not None,
                dual=dual,
            ),
            stdout=log,
            stderr=log,
        )
        stack.callback(shutdown, app)
        for _ in range(150):
            if app.poll() is not None:
                raise RuntimeError(f"{program} exited {app.returncode}")
            if internal.is_socket():
                break
            time.sleep(0.03)
        else:
            raise TimeoutError("Xvfb start")
        time.sleep(0.15)
        old = os.environ.get("XAUTHORITY")
        # Expose only the private UNIX socket for the initial local connection.
        # The path must be unused; the listening side requires our private cookie.
        sock.symlink_to(internal)
        try:
            os.environ["XAUTHORITY"] = str(auth)
            d = display.Display(name)
            stack.callback(d.close)
            # Dedicated second connection for physical events. Never share
            # the capture connection's receive buffer with another thread.
            input_display = display.Display(name)
            stack.callback(input_display.close)
        finally:
            sock.unlink(missing_ok=True)
            if old is None:
                os.environ.pop("XAUTHORITY", None)
            else:
                os.environ["XAUTHORITY"] = old
        screen = Screen(d)
        screen.actor = Screen(input_display)
        for _ in range(140):
            if app.poll() is not None:
                raise RuntimeError(f"{program} exited {app.returncode}")
            if screen.setup(companion=reference is not None, dual=dual):
                break
            time.sleep(0.1)
        else:
            raise TimeoutError(program)
        time.sleep(1.5 if program == "sheet" else 0.85)
        screen.image().save(root / "initial.png")
        yield screen
        screen.image().save(root / "final.png")


if __name__ == "__main__":
    import sys

    for kind in sys.argv[2:]:
        dest = Path(sys.argv[1]) / kind
        try:
            with guest(dest, kind, {"note.txt": "Borrador 27\n", "mesa.txt": "7\n"}):
                print(kind, "OK", flush=True)
        except (OSError, RuntimeError, TimeoutError, error.DisplayError) as e:
            print(kind, repr(e), flush=True)
            if (dest / "guest.log").exists():
                print((dest / "guest.log").read_text()[-650:])
