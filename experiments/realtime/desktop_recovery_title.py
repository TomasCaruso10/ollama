"""One-time geometry control for synthetic desktops. No model-facing hints."""

import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from Xlib import X, error

import desktop_recovery_transfer as lab
from desktop_audit import ensure
from desktop_lab import guest
from desktop_tandem import ARITH, FORM, Pointer

NOTES = (
    "=21*6",
    "87 - 42",
    "=33+28",
    "48 + 47",
    "=37*4",
    "96 - 57",
    "=86-18",
    "15 * 7",
    "=59+17",
    "143 - 58",
)
PLAIN = {1, 2, 5, 6, 9}
TAGS = tuple("revHeader" + str(i) for i in range(1, 11))
WIDTHS = {"covered": 800, "shown": 420}


def sequence(number):
    ensure(type(number) is int and 1 <= number <= len(NOTES), "wrong pair")
    return ("covered", "shown") if number in PLAIN else ("shown", "covered")


def place(sc, width, height):
    """Change only the background rectangle. No application or widget lookup."""
    ensure(width in WIDTHS.values() and height in (600, 616), "wrong size")
    windows = {}
    for w in sc.root.query_tree().children:
        try:
            g = w.get_geometry()
            if (
                w.get_attributes().map_state == X.IsViewable
                and g.width > 350
                and g.height >= 500
            ):
                ensure(g.x not in windows, "overlapping guests")
                windows[g.x] = w
        except error.BadWindow:
            pass
    ensure(set(windows) == {0, 206}, "unexpected geometry")

    def bounds():
        return {
            str(x): [g.x, g.y, g.width, g.height]
            for x, w in windows.items()
            for g in (w.get_geometry(),)
        }

    original = {"0": [0, 0, 800, 600], "206": [206, 0, 594, height]}
    ensure(bounds() == original, "changed original layout")
    windows[0].configure(width=width)
    sc.d.sync()
    time.sleep(0.6)
    rects = bounds()
    ensure(rects == original | {"0": [0, 0, width, 600]}, "wrong placement")
    return rects


@contextmanager
def source(path, program, files, *, reference):
    name = Path(path).name.rstrip("0123456789")
    with guest(path, program, files, reference=reference) as sc:
        rects = place(sc, WIDTHS[name], {"calc": 616, "sheet": 600}[program])
        screen = Pointer(sc)
        with (path / "placement.json").open("x") as stream:
            json.dump(rects, stream, sort_keys=True)
        screen.image().save(path / "initial-view.png")
        yield screen
        screen.image().save(path / "final-view.png")


@contextmanager
def conditions():
    old = lab.CASES, lab.PAIRS, lab.pair
    data = {}
    pairs = []
    for i, note in enumerate(NOTES, 1):
        pair = sequence(i)
        pairs.append(tuple(which + str(i) for which in pair))
        for key in pairs[-1]:
            app, goal = ("sheet", FORM) if i % 2 else ("calc", ARITH)
            data[key] = (app, {}, goal, note + "\n")
    try:
        lab.CASES, lab.PAIRS = data, tuple(pairs)
        yield
    finally:
        lab.CASES, lab.PAIRS, lab.pair = old


def design():
    with conditions():
        return [lab.plan(i) for i in range(1, len(NOTES) + 1)]


if __name__ == "__main__":
    if sys.argv[1:] == ["design"]:
        print(json.dumps(design(), ensure_ascii=False))
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with conditions():
            lab.pair = source
            lab.run(*sys.argv[2:])
    else:
        sys.exit("design | run PATH HOST PEER PAIR MODE")
