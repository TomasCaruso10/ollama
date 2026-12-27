"""Silent, synchronized *recorded* trial pairs, never edited model responses.

Each panel starts at its own goal (t=0). Quicker trials freeze at their
last recorded frame and explicitly display 'Fin' rather than stretching.
"""

import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from demo import font
from desktop_audit import verify
from desktop_replay import BG, HI, INK, NOTE, WARN, view


def trial(path):
    counts = verify(path)
    rows = [
        json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()
    ]
    origin = rows[0][0]
    truth = json.loads((path / "stimulus.json").read_text())
    if not truth["switched"] or not counts["physical_events"]:
        raise ValueError("missing switch or physical actuation")
    return {
        "dir": path,
        "events": [(ts - origin, k, p) for ts, k, p in rows],
        "duration": rows[-1][0] - origin,
        "pair": truth["values"],
        "report": counts,
        "mode": json.loads((path.parent / "plan.json").read_text())["mode"],
        "goal": rows[0][2]["goal"],
    }


def paint(frame, d, x, t, case):
    paired = case["mode"] == "parallel"
    status = "Recibiendo pantalla"
    screen = None
    operation = None
    sent = 0
    counted = False
    proposal = None
    details = []
    for ts, kind, p in case["events"]:
        if ts > t:
            break
        if kind in ("frame", "local_frame"):
            screen = case["dir"] / (p["sha"] + ".jpg")
        elif kind == "ask" and paired:
            status = "Preparando la vista"
        elif kind == "first":
            if not counted:
                details.append(
                    (ts, "Primer fragmento" if paired else "Primer token", NOTE)
                )
            counted = True
            status = "Generando"
        elif kind == "revision":
            details.append(
                (
                    ts,
                    "Cambio de imagen"
                    if p.get("reason") == "scene"
                    else "Interrupción",
                    WARN,
                )
            )
            status = "Interrumpiendo"
        elif kind == "discard":
            details.append((ts, "Salida anterior descartada", WARN))
            status = "Leyendo otra vez"
        elif kind == "result" and p.get("text"):
            proposal = p["text"]
        elif kind == "execute":
            operation = p
            if paired:
                details.append((ts, proposal or "…", HI))
            status = "Entrada física"
        elif kind == "executed":
            sent = p.get("characters_sent", 0)
            if sent:
                details.append((ts, "Teclado · " + str(sent) + " caracteres", HI))
                status = "Se enviaron las teclas"
        elif kind == "end":
            status = "Fin · imagen final"

    def write(dx, y, txt, sz, colour=INK, bold=False):
        d.text((x + dx, y), txt, fill=colour, font=font(sz, bold))

    label = {
        "hold": "Sin revisar la propuesta",
        "watch": "Con sustitución visual",
        "parallel": case.get("label"),
    }[case["mode"]]
    d.rounded_rectangle(
        (x, 117, x + 596, 740), radius=19, fill="#111f2d", outline="#2a4158"
    )
    write(20, 131, label, 23, HI if case["mode"] == "watch" else INK, True)
    write(20, 166, f"{min(t, case['duration']):05.2f} s   ·   {status}", 17, NOTE)
    if screen is not None:
        raw = view(screen)
        frame.paste(raw.resize((556, 252), box=(0, 0, 800, 363)), (x + 20, 203))
        # Magnify the same line to make individual digit and cursor changes legible.
        if paired:
            for inset, (a, b, txt) in enumerate(
                ((7, 161, "REFERENCIA"), (212, 366, "DESTINO"))
            ):
                write(22 + 284 * inset, 465, txt, 13, NOTE, True)
                frame.paste(
                    raw.crop((a, 57, b, 92)).resize(
                        (272, 62), Image.Resampling.LANCZOS
                    ),
                    (x + 20 + 284 * inset, 484),
                )
        else:
            frame.paste(
                raw.crop((7, 51, 285, 91)).resize(
                    (556, 80), resample=Image.Resampling.LANCZOS
                ),
                (x + 20, 467),
            )
    else:
        write(20, 297, "Esperando el primer cuadro", 18, NOTE)
    write(20, 554, "ÚLTIMA SALIDA COMPLETA", 14, NOTE, True)
    shown = proposal or "…"
    if len(shown) > 30:
        raise ValueError("not a one-line test")
    colour = INK
    if sent and operation and operation["op"] == "TYPE":
        colour = HI if operation["args"][0] == case["pair"][1] else WARN
    write(20, 578, shown, 26, colour, True)
    for i, (when, what, c) in enumerate(details[-4:]):
        write(20, 622 + 25 * i, f"{when:04.2f}", 16, NOTE)
        write(107, 622 + 25 * i, what, 16, c, True)


def copy_trial(path, label):
    from desktop_paircheck import evidence

    info, _ = evidence(path.parent, path.name)
    if not info["file"] or not info["unchanged"]:
        raise ValueError("copy comparison needs two verified files")
    rows = [json.loads(s) for s in (path / "events.jsonl").read_text().splitlines()]
    origin = rows[0][0]
    return {
        "dir": path,
        "events": [(t - origin, k, p) for t, k, p in rows],
        "duration": rows[-1][0] - origin,
        "mode": "parallel",
        "report": verify(path),
        "goal": info["goal"],
        "pair": ("", info["reference"]),
        "label": label,
    }


def make(a, b, paired=False):
    if paired:
        left, right = copy_trial(a, "Primera nota"), copy_trial(b, "Segunda nota")
        if left["goal"] != right["goal"] or left["pair"] == right["pair"]:
            raise ValueError("not a paired trial")
    else:
        left, right = trial(a), trial(b)
    if not paired and (
        (left["mode"], right["mode"]) != ("hold", "watch")
        or left["pair"] != right["pair"]
        or left["goal"] != right["goal"]
    ):
        raise ValueError("unpaired observations")
    if left["report"]["stalls"] or right["report"]["stalls"]:
        raise ValueError("network intervention in sample")
    for tick in range(math.ceil(10 * max(left["duration"], right["duration"])) + 1):
        frame = Image.new("RGB", (1280, 800), BG)
        draw = ImageDraw.Draw(frame)
        draw.text(
            (32, 20),
            "JARVIS   /   REALTIME ENGINE     +     INKLING 2 MINI",
            font=font(18, True),
            fill=HI,
        )
        draw.text(
            (32, 49),
            "Misma orden, dos datos distintos en pantalla"
            if paired
            else "La pantalla cambia mientras el modelo responde",
            font=font(29, True),
            fill=INK,
        )
        draw.text(
            (32, 89),
            left["goal"]
            if paired
            else "La misma orden: transcribir los cuatro dígitos visibles. La ventana cambia tras el primer token.",
            font=font(17, False),
            fill=NOTE,
        )
        paint(frame, draw, 32, tick / 10, left)
        paint(frame, draw, 652, tick / 10, right)
        draw.text(
            (32, 757),
            (
                "Archivos de destino verificados  ·  Dos ensayos en tiempo real  ·  Recorte y ampliaciones de los píxeles originales"
                if paired
                else "Dos ensayos reales  ·  Tiempo desde la orden  ·  Recorte y lupa sobre la misma línea  ·  Sin audio"
            ),
            font=font(17, False),
            fill=NOTE,
        )
        yield frame


def main(target, a, b, *cases):
    if Path(target).exists():
        raise FileExistsError(target)
    cmd = [
        "gst-launch-1.0",
        "-q",
        "fdsrc",
        "fd=0",
        "!",
        "rawvideoparse",
        "format=rgb",
        "width=1280",
        "height=800",
        "framerate=10/1",
        "!",
        "videoconvert",
        "!",
        "video/x-raw,format=I420",
        "!",
        "vp8enc",
        "deadline=1",
        "target-bitrate=2100000",
        "threads=4",
        "!",
        "webmmux",
        "!",
        "filesink",
        "location=" + target,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
        for c in cases:
            frames = (
                make(Path(a), Path(b), True)
                if c == "--reference"
                else make(Path(a) / c, Path(b) / c)
            )
            for i, frame in enumerate(frames):
                p.stdin.write(frame.tobytes())
            print(c, i + 1)
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("video encoding failed")


if __name__ == "__main__":
    main(*sys.argv[1:])
