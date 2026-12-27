"""Single-action grammar and physical events. No application state or task labels."""

import re
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    op: str
    args: tuple = ()


MODS = {"CTRL": "Control_L", "SHIFT": "Shift_L", "ALT": "Alt_L"}
KEYS = {
    k.upper(): k
    for k in (
        "Return",
        "Tab",
        "Escape",
        "BackSpace",
        "Delete",
        "Home",
        "End",
        "Left",
        "Right",
        "Up",
        "Down",
        "space",
        *(f"F{i}" for i in range(1, 13)),
        "Insert",
        "Page_Up",
        "Page_Down",
    )
}
KEYS.update(ENTER="Return", ESC="Escape")
KEYS.update({c.upper(): c for c in "abcdefghijklmnopqrstuvwxyz0123456789"})


def parse(raw, size, mouse_only=False):
    if isinstance(raw, str):
        raw = raw.removesuffix("\n").removesuffix("\r")
        if re.fullmatch(
            r"(?i)(?:(?:CTRL|ALT|SHIFT)\+)+(?:[a-z0-9]+)|Enter|Return|Tab|Escape|BackSpace|Delete|Home|End|Left|Right|Up|Down|F(?:[1-9]|1[0-2])",
            raw,
        ):
            raw = "KEY " + raw
    if not isinstance(raw, str) or not raw.isascii() or not raw.isprintable():
        raise ValueError("one ASCII line required")
    name, sep, rest = raw.partition(" ")
    op = name.upper()
    if op in ("DONE", "WAIT") and not sep:
        return Action(op)
    if op == "TYPE" and not mouse_only and 1 <= len(rest) <= 96:
        return Action(op, (rest,))
    if op == "KEY" and not mouse_only:
        *mods, key = rest.upper().split("+")
        if len(mods) == len(set(mods)) and all(k in MODS for k in mods) and key in KEYS:
            return Action(op, tuple([MODS[m] for m in mods] + [KEYS[key]]))
    n = {"CLICK": 2, "DOUBLE": 2, "RIGHT": 2, "MOVE": 2, "DRAG": 4}.get(op)
    if n and re.fullmatch(r"[0-9]{1,4}" + r"( [0-9]{1,4})" * (n - 1), rest):
        coords = tuple(map(int, rest.split()))
        if all(v < size[i % 2] for i, v in enumerate(coords)):
            return Action(op, coords)
    if op == "SCROLL" and re.fullmatch(r"-?[1-6]", rest):
        return Action(op, (int(rest),))
    raise ValueError("unknown action or invalid parameters")


def perform(screen, action, current=lambda: True):
    from Xlib import XK, X
    from Xlib.ext import xtest

    d = screen.d

    def event(kind, detail=0, **kw):
        def emit():
            xtest.fake_input(d, kind, detail, **kw)
            d.flush()

        # Key and button releases are cleanup, not new actions. Always
        # release what we pressed even if the order was just superseded.
        if kind not in (X.KeyRelease, X.ButtonRelease) and hasattr(current, "emit"):
            return current.emit(emit)
        emit()
        return True

    def chord(codes):
        held = []
        try:
            for code in codes:
                if not current():
                    return
                if not event(X.KeyPress, code):
                    return
                held.append(code)
        finally:
            for code in reversed(held):
                event(X.KeyRelease, code)
        d.sync()
        return True

    def code(name):
        v = d.keysym_to_keycode(XK.string_to_keysym(name))
        if not v:
            raise ValueError("unmapped key")
        return v

    def move(x, y):
        event(X.MotionNotify, root=screen.root, x=x, y=y)

    def button(k):
        if event(X.ButtonPress, k):
            event(X.ButtonRelease, k)

    op, args = action.op, action.args
    if not current():
        return False
    if op == "KEY":
        chord([code(k) for k in args])
    elif op == "TYPE":
        # Resolve the entire string before sending any character.
        strokes = []
        for ch in args[0]:
            key = d.keysym_to_keycode(ord(ch))
            if key and d.keycode_to_keysym(key, 0) == ord(ch):
                strokes.append([key])
            elif key and d.keycode_to_keysym(key, 1) == ord(ch):
                strokes.append([code("Shift_L"), key])
            else:
                raise ValueError("unmapped character")
        for stroke in strokes:
            if not current():
                return False
            if not chord(stroke):
                return False
            if hasattr(current, "characters"):
                current.characters += 1
            time.sleep(0.015)
    elif op in ("MOVE", "CLICK", "RIGHT", "DOUBLE", "DRAG"):
        move(*args[:2])
        d.sync()
        if not current():
            return False
        if op == "DRAG":
            if not event(X.ButtonPress, 1):
                return False
            try:
                for j in range(1, 21):
                    if not current():
                        return False
                    move(
                        *(
                            round(args[i] + (args[i + 2] - args[i]) * j / 20)
                            for i in range(2)
                        )
                    )
                    time.sleep(0.012)
            finally:
                event(X.ButtonRelease, 1)
        elif op != "MOVE":
            button(3 if op == "RIGHT" else 1)
            if op == "DOUBLE":
                time.sleep(0.06)
                if not current():
                    return False
                button(1)
    elif op == "SCROLL":
        for _ in range(abs(args[0])):
            if not current():
                return False
            button(5 if args[0] > 0 else 4)
    elif op not in ("WAIT", "DONE"):
        raise ValueError("unsupported")
    d.sync()
    return current()
