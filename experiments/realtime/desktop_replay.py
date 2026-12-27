"""Real-time silent replay from the measured capture timestamps, not a re-run."""

import functools
import json
import math
import subprocess
import sys
import textwrap
from pathlib import Path

from demo import font
from desktop_audit import verify
from PIL import Image, ImageDraw


@functools.lru_cache(maxsize=16)
def view(path):
    with Image.open(path) as im:
        return im.convert("RGB").resize((800, 600), Image.Resampling.LANCZOS)


BG = "#0a1120"
INK = "#eef5ff"
NOTE = "#a5b5cd"
HI = "#51e2c1"
WARN = "#ffba76"


def playback(path):
    if (path / "takeover.json").is_file():
        from desktop_takeover import panel_frames

        yield from panel_frames(path)
        return
    report = verify(path)
    events = [
        json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()
    ]
    start = events[0][0]
    end = events[-1][0]
    meta = (
        json.loads((path.parent / "backend.json").read_text())
        if (path.parent / "backend.json").exists()
        else {"backend": "Inkling"}
    )
    idx = n = 0
    screen = None
    cards = []
    goal = ""
    state = ""
    pointer = None
    revisions = {}
    last_change = None
    first_after = None
    discarded_ms = None
    for step in range(math.ceil((end - start) * 10) + 1):
        limit = start + step / 10
        while idx < len(events) and events[idx][0] <= limit:
            t, k, p = events[idx]
            idx += 1
            if k in ("frame", "local_frame"):
                screen = path / (p["sha"] + ".jpg")
                n += 1
            elif k in ("goal", "input"):
                if p.get("kind") != "stop":
                    goal = p.get("goal", p.get("text", ""))
                state = {"draft": "Editando · sin ejecutar", "stop": "Freno local"}.get(
                    p.get("kind"), "Nueva consigna"
                )
            elif k == "revision":
                goal = p["goal"]
                revisions[p["id"]] = t
                last_change = t
                first_after = discarded_ms = None
                cards.append((t, "Cancelación", WARN))
                state = "Cambio visual" if p["reason"] == "scene" else "Cambio de orden"
            elif k == "discard":
                discarded_ms = round(1000 * (t - revisions[p["id"]]))
                cards.append((t, f"Descartada · {discarded_ms} ms", WARN))
            elif k == "ask":
                state = "Procesando imagen"
            elif k == "prime":
                state = "Leyendo borrador"
            elif k == "bound":
                state = "Nueva imagen incorporada"
            elif k == "first":
                state = "Generando respuesta"
            elif k == "result" and p["text"] is not None:
                raw = p["text"].rstrip().replace("\n", " ↵ ")
                cards.append((t, raw, INK))
            elif k == "execute":
                if (
                    last_change is not None
                    and first_after is None
                    and p["op"] not in ("WAIT", "DONE")
                ):
                    first_after = t - last_change
                state = (
                    "Entrada enviada"
                    if p["op"] not in ("DONE", "WAIT")
                    else ("El modelo dice DONE" if p["op"] == "DONE" else "Espera")
                )
                if p["op"] in ("CLICK", "DOUBLE", "RIGHT", "MOVE"):
                    pointer = (t, *p["args"])
            elif k == "interrupted":
                state = "Acción interrumpida"
            elif k == "idle":
                state = "Esperando otra orden"
                if "observe" in p:
                    state = "Sigue observando"
                    cards.append((t, "En observación", HI))
            elif k == "wake":
                cards.append((t, "Cambio en pantalla", WARN))
                state = "Reevaluando la misma orden"
            elif k == "end":
                state = "Fin de sesión"
        frame = Image.new("RGB", (1280, 800), BG)
        d = ImageDraw.Draw(frame)

        def put(x, y, s, size, c=INK, bold=False, d=d):
            d.text((x, y), s, font=font(size, bold), fill=c)

        put(32, 23, "JARVIS   /   REALTIME ENGINE", 20, HI, True)
        engine_label = (
            "Terra   ·   Responses API"
            if meta["backend"] == "Terra"
            else f"{meta['backend']}   ·   M1 Max"
        )
        put(
            1140 - d.textlength(engine_label, font=font(18, False)),
            24,
            engine_label,
            18,
            NOTE,
        )
        put(1154, 21, f"{step / 10:05.1f} s", 23, INK, True)
        for height, count in ((24, 2), (21, 3), (18, 3), (15, 4)):
            lines = textwrap.wrap(goal, max(12, int(1930 / height)))
            if len(lines) <= count and all(
                d.textlength(line, font=font(height, True)) < 1215 for line in lines
            ):
                break
        for i, row in enumerate(lines[:count]):
            if i == count - 1 and len(lines) > count:
                row = row.rstrip() + "…"
            put(32, 56 + i * (height + 4), row, height, INK, True)
        if screen:
            frame.paste(view(screen), (32, 132))
        if pointer and 0 <= limit - pointer[0] < 0.65:
            x, y = pointer[1] + 32, pointer[2] + 132
            d.ellipse((x - 13, y - 13, x + 13, y + 13), outline="#fa5757", width=4)
        put(864, 133, "RESPUESTAS Y EVENTOS", 17, HI, True)
        for j, (t, action, col) in enumerate(cards[-8:]):
            y = 182 + j * 57
            put(865, y, f"{t - start:04.1f}", 16, NOTE)
            for i, row in enumerate(textwrap.wrap(action, 22)[:2]):
                put(925, y - 4 + i * 23, row, 18, col, True)
        d.line((865, 650, 1242, 650), fill="#435569")
        put(865, 669, state, 21, HI, True)
        if first_after is not None:
            put(865, 706, f"Primera acción nueva: {first_after:.2f} s", 17, HI)
        else:
            put(
                865,
                706,
                f"Cuadros: {n} / {report['frames'] + report['local_only']}",
                17,
                NOTE,
            )
        put(
            32,
            757,
            "Ubuntu aislado   ·   Pantalla, mouse y teclado   ·   Tiempo real   ·   Sin audio",
            18,
            NOTE,
        )
        put(1018, 757, "DONE ≠ éxito verificado", 16, WARN)
        yield frame


def video(target, *cases):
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
        "target-bitrate=1900000",
        "threads=4",
        "!",
        "webmmux",
        "!",
        "filesink",
        "location=" + target,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for source in cases:
            for i, frame in enumerate(playback(Path(source))):
                proc.stdin.write(frame.tobytes())
            print(source, i + 1)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("video encoding failed")


if __name__ == "__main__":
    video(*sys.argv[1:])
