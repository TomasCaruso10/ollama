"""Ten 6 s excerpts, real time within each excerpt. No live control or audio."""

import bisect
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from demo import font
from desktop_audit import ensure, verify
from desktop_replay import BG, HI, INK, NOTE, WARN, view

# seconds in the original trial, relative to its first event.
SHOW = [
    (
        "xmasSubtleC/view00",
        0.3,
        "revision",
        "CAMBIO DE PANTALLA",
        "Cambia una cifra",
        "La referencia de la izquierda pasa de 3891 a 3821. La consulta se revisa sin recibir otra orden.",
        "Retiró la consulta anterior.",
    ),
    (
        "xmasSubtleC/view00",
        7.5,
        "TYPE",
        "MISMA SESIÓN",
        "Usa el dato nuevo",
        "La imagen cambió antes de que terminara de decidir. Inkling eligió escribir el nuevo código de la izquierda.",
        "Guardó 3821, no 3891.",
    ),
    (
        "xmasFieldHold/parcel",
        7.5,
        "DRAG",
        "ARCHIVOS",
        "Arrastra el archivo",
        "Tenía que mover muelle.txt a Entrada y dejar orilla.txt donde estaba. Envió dos coordenadas.",
        "Movió solo muelle.txt.",
    ),
    (
        "xmasFieldHold/ticket",
        17.8,
        "TYPE",
        "EDITOR",
        "Lee el remito",
        "Hay tres números en la nota izquierda. Se pidió llevar al documento de la derecha solo el del remito.",
        "Guardó 2956.",
    ),
    (
        "xmasFieldHold/total",
        13.0,
        "TYPE",
        "CALCULADORA",
        "Opera con la ficha",
        "La operación viene de la pantalla. No estaba escrita en el pedido. El modelo pulsó las teclas de la calculadora.",
        "19 × 6 = 114.",
    ),
    (
        "xmasFieldHold/rows",
        41.8,
        "TYPE",
        "CALC",
        "Invierte el orden",
        "Sur figura primero en la nota. La planilla pide Norte arriba. B2 ya tiene 42; ahora escribe 83 en B3.",
        "Confirmó ambas celdas.",
    ),
    (
        "xmasFieldHold/sign",
        29.5,
        "TYPE",
        "EDICIÓN PARCIAL",
        "Cambia una palabra",
        "Seleccionó PENDIENTE con un doble clic. Ahora reemplaza esa palabra por Costa y conserva el resto de la línea.",
        "Guardó la línea correcta.",
    ),
    (
        "xmasContractG/briefright",
        109.5,
        "TYPE",
        "FALLO · TRES PROGRAMAS",
        "Ya había un 5",
        "La cuenta de la ficha era 54 + 29. Un clic había dejado un 5 en la calculadora. El modelo escribió sin borrarlo.",
        "Calculó 554 + 29 = 583.",
    ),
    (
        "xmasContractG/briefright",
        165.0,
        "TYPE",
        "MISMO FALLO",
        "Guarda el error",
        "Después de obtener 583, el modelo lo llevó a la nota. Nadie corrigió su elección. Anunció el fin de la tarea.",
        "Guardó 583 en lugar de 83.",
    ),
    (
        "xmasPointerA2/live",
        14.8,
        "interrupted",
        "INTERRUPCIÓN",
        "Freno del operador",
        "Un gesto de prueba en el panel interrumpe la escritura. No se deshacen las letras ya enviadas. Después se confirmó otro pedido.",
        "11 letras antes del retiro.",
    ),
]


def cut(folder, begin, mark):
    verify(folder)
    raw = (folder / "events.jsonl").read_bytes()
    events = [json.loads(l) for l in raw.splitlines()]
    anchor = events[0][0]
    events = [(t - anchor, k, p) for t, k, p in events]
    ensure(events[-1][0] >= begin + 5.9, "clip runs beyond recorded scene")
    images = [(t, p["sha"]) for t, k, p in events if k in ("frame", "local_frame")]
    times = [t for t, _ in images]
    samples = []
    marks = [
        (t, k, p)
        for t, k, p in events
        if (k in ("revision", "interrupted") or k == "execute")
        and begin <= t < begin + 6
    ]
    ensure(any(k == mark or p.get("op") == mark for _, k, p in marks), "wrong event")
    for tick in range(60):
        t = begin + tick / 10
        n = bisect.bisect_right(times, t) - 1
        ensure(n >= 0 and 0 <= t - times[n] < 0.45, "gap during excerpt")
        visible = [(e, k, p) for e, k, p in marks if e <= t]
        command = ""
        if visible:
            _, kind, p = visible[-1]
            if kind == "revision":
                command = "Revisar la vista"
            elif kind == "interrupted":
                command = "Freno · " + str(p["characters_sent"]) + " letras"
            else:
                command = " ".join([p["op"]] + [str(a) for a in p["args"]])
        samples.append((t, images[n][1], command))
    return hashlib.sha256(raw).hexdigest(), samples


def paint(number, tick, t, image, command):
    _, _, _, group, title, desc, outcome = SHOW[number]
    accent = WARN if number in (7, 8) else HI
    img = Image.new("RGB", (1280, 800), BG)
    d = ImageDraw.Draw(img)

    def line(x, y, text, size=22, fg=INK, bold=False, room=385):
        f = font(size, bold)
        ensure(d.textlength(text, font=f) <= room, text)
        d.text((x, y), text, fill=fg, font=f)

    line(
        28,
        18,
        "JARVIS   /   REALTIME ENGINE     +     INKLING 2 MINI",
        18,
        HI,
        True,
        810,
    )
    line(28, 51, title, 34, INK, True, 806)
    line(865, 19, f"TOMA   {number + 1:02d}  /  10", 18, accent, True)
    line(865, 56, group, 20, INK, True)
    d.rounded_rectangle((20, 110, 834, 724), radius=7, fill="#30425d")
    img.paste(image, (27, 117))
    line(865, 120, "LO QUE PASÓ", 16, NOTE, True)
    y = 159
    s = ""
    for w in desc.split():
        if d.textlength((s + " " + w).strip(), font=font(22, False)) > 379:
            line(865, y, s)
            y += 31
            s = ""
        s = (s + " " + w).strip()
    line(865, y, s)
    ensure(y < 393, "caption too long")
    d.line((865, 409, 1240, 409), fill="#384657")
    line(865, 432, "EVENTO EN ESTE FRAGMENTO", 16, NOTE, True)
    line(865, 470, command or "Esperando…", 20, HI if command else NOTE, True)
    line(865, 552, "VERIFICACIÓN POSTERIOR", 16, NOTE, True)
    line(865, 589, outcome, 21, accent, True)
    line(865, 670, f"Reloj del ensayo:  {t:.1f} s", 19, NOTE)
    for i in range(10):
        x = 27 + i * 123
        d.rectangle((x, 743, x + 114, 747), fill="#31445d")
        if i <= number:
            width = 114 if i < number else round(114 * (tick + 1) / 60)
            d.rectangle((x, 743, x + width, 747), fill=WARN if i in (7, 8) else HI)
    line(
        27,
        762,
        "10 extractos de 6 s  ·  Cortes entre tomas  ·  Velocidad real  ·  Escritorio aislado",
        17,
        NOTE,
        False,
        870,
    )
    line(1120, 762, "%04.1f / 60 s" % ((number * 60 + tick) / 10), 17, NOTE, False, 145)
    return img


def run(base, name, preview=False):
    root = Path(base)
    dst = root / (name + ".webm")
    ledger = root / (name + ".cuts.json")
    ensure(not dst.exists() and not ledger.exists(), "new export name required")
    review = {}
    for i, (path, start, op, *_) in enumerate(SHOW):
        digest, frames = cut(root / path, start, op)
        review[i] = {"path": path, "events": digest, "samples": frames}
        for n, frame in enumerate(frames):
            t, h, cmd = frame
            if n in (0, 44, 59) or cmd != frames[n - 1][2]:
                screen = paint(i, n, t, view(root / path / (h + ".jpg")), cmd)
                if preview and n == 44:
                    screen.save(root / f"{name}-{i}.png")
    if preview:
        return
    pipeline = [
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
        "threads=3",
        "target-bitrate=2500000",
        "!",
        "webmmux",
        "!",
        "filesink",
    ] + ["location=" + str(dst)]
    with subprocess.Popen(pipeline, stdin=subprocess.PIPE) as proc:
        for i, row in review.items():
            for tick, (t, h, cmd) in enumerate(row["samples"]):
                page = paint(i, tick, t, view(root / row["path"] / (h + ".jpg")), cmd)
                proc.stdin.write(page.tobytes())
        proc.stdin.close()
        ensure(proc.wait() == 0, "video encoding failed")
    with ledger.open("x") as out:
        json.dump(
            {"sha256": hashlib.sha256(dst.read_bytes()).hexdigest(), "takes": review},
            out,
            indent=1,
        )


if __name__ == "__main__":
    run(*sys.argv[1:3], preview=sys.argv[3:] == ["preview"])
