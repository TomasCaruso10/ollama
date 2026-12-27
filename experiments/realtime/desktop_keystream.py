"""Physical transport laboratory, not a desktop task and not a model score.

A fresh isolated Xvfb only. Two solid-color synthetic targets created by
this test count presses, never payloads. Never opens a user display or
inspects the events of another X11 client/application. No content recovery.
"""

import hashlib
import io
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from Xlib import X

from desktop_actions import Action, perform
from desktop_audit import ensure
from desktop_continuity import TypingPermit, verify_trace
from desktop_input import Permit, TextInput
from desktop_lab import guest
from desktop_scene import delta, pixels


def capture(sc):
    out = io.BytesIO()
    sc.image().save(out, format="JPEG", quality=91)
    return out.getvalue()


def checks(sc, case, size, clock_hz=10):
    # Both destinations belong to this probe inside the private X server.
    display = sc.d

    def target(color, width=800):
        return sc.root.create_window(
            0,
            0,
            width,
            600,
            0,
            X.CopyFromParent,
            X.InputOutput,
            X.CopyFromParent,
            background_pixel=color,
            event_mask=X.KeyPressMask,
        )

    a = target(0x112234)
    width = {"ten": 80, "five": 40, "four": 32}.get(case, 800)
    b = target(0x112234 if case == "identical" else 0xBADDFA, width)

    def activate(w):
        w.map()
        w.configure(stack_mode=X.Above)
        w.set_input_focus(X.RevertToParent, X.CurrentTime)
        display.sync()

    activate(a)
    raw_ref = sc.image()
    ref = capture(sc)
    before = pixels(ref)
    timing = []

    def once(actor, mode, offset):
        b.unmap()
        activate(a)
        ensure(delta(before, pixels(capture(sc))) == 0, "uncontrolled fixture")
        text = TextInput()
        seq = text.submit("commit", "signal").seq
        permission = Permit(text, seq, lambda: True)
        latest = before
        if mode != "original":
            permission = TypingPermit(
                text,
                seq,
                lambda: True,
                raw_ref,
                sc.actor.image if mode == "stroke" else lambda: latest,
                size,
            )
        # Only lowercase ASCII: exactly one key press for each character.
        act = Action("TYPE", ("x" * size,))
        started = time.monotonic()
        due = started + 1 / clock_hz
        until = started + max(12, size / clock_hz + 6)
        future = actor.submit(perform, sc.actor, act, permission)
        switch = None
        samples = 0
        detect = None
        while not future.done():
            now = time.monotonic()
            ensure(now < until, "stuck writer")
            if switch is None and case != "static" and now >= started + offset:
                activate(b)
                switch = time.monotonic()
            if now >= due:
                stamp = time.monotonic()
                image = capture(sc)
                latest = pixels(image)
                samples += 1
                if detect is None and delta(before, pixels(image)) > 24000:
                    detect = stamp
                due += 1 / clock_hz
            time.sleep(0.001)
        complete = future.result()
        end = time.monotonic()
        display.sync()
        counts = [0, 0]
        ids = [a.id, b.id]
        while display.pending_events():
            event = display.next_event()
            if event.type == X.KeyPress and event.window.id in ids:
                counts[ids.index(event.window.id)] += 1
        ensure(sum(counts) == permission.characters, "loss or duplicate")
        if case != "static":
            ensure(switch and counts[0] > 0, "no switch during typing")
        if complete:
            ensure(sum(counts) == size, "false completion")
        report = permission.measurements(started)
        if mode != "original":
            verify_trace(report, size, complete, end - started)
        trip = report.get("typing_watch", {}).get("trip")
        timing.append(
            {
                "mode": mode,
                "case": case,
                "offset": round(offset * 1000, 1),
                "pressed": counts,
                "complete": complete,
                "elapsed": round((end - started) * 1000, 2),
                "first_different_capture_ms": round((detect - switch) * 1000, 2)
                if detect is not None and switch is not None
                else None,
                "samples": samples,
                "interrupt_ms": round((started + trip - switch) * 1000, 2)
                if trip is not None and switch
                else None,
                "report": report,
            }
        )

    try:
        with ThreadPoolExecutor(max_workers=1) as actor:
            for mode in ("original", "camera", "stroke"):
                for phase in (
                    range(0, 100, 5)
                    if case == "changed"
                    else [0, 38, 77]
                    if case in ("ten", "five", "four")
                    else [40]
                ):
                    once(actor, mode, 0.2 + phase / 1000)
    finally:
        a.destroy()
        b.destroy()
        display.sync()
    return timing


def summary(rows):
    for name, mode in sorted({(r["case"], r["mode"]) for r in rows}):
        selected = [r for r in rows if (r["case"], r["mode"]) == (name, mode)]
        leaked = [r["pressed"][1] for r in selected]
        print(
            name,
            mode,
            len(selected),
            "complete",
            sum(r["complete"] for r in selected),
            "second target",
            min(leaked),
            statistics.median(leaked),
            max(leaked),
            "duration",
            statistics.median(r["elapsed"] for r in selected),
        )


def run(path):
    root = Path(path)
    root.mkdir(mode=0o700, parents=True)
    with guest(root / "pads", "text", {"note.txt": ""}) as sc:
        data = [
            entry
            for case in ("changed", "static", "identical", "ten", "five", "four")
            for entry in checks(sc, case, 64)
        ]
    b = json.dumps(data, sort_keys=True).encode()
    with (root / "probe.json").open("xb") as dst:
        dst.write(b)
    print(hashlib.sha256(b).hexdigest())
    summary(data)


if __name__ == "__main__":
    run(*sys.argv[1:])
