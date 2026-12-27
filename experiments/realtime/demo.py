"""Offline comparison of two verified traces, aligned at camera start."""

import bisect
import functools
import io
import json
import subprocess
import sys
from pathlib import Path

from camera import frame
from diagnostics import inspect
from PIL import Image, ImageDraw, ImageFont


@functools.lru_cache(maxsize=96)
def picture(i, width, w):
    im = Image.open(io.BytesIO(frame(i, 10, width))).convert("RGB")
    return im.resize((w, w * 3 // 4), Image.Resampling.LANCZOS)


@functools.cache
def font(size, bold):
    return ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans"
        + ("-Bold" if bold else "")
        + ".ttf",
        size,
    )


def load(path):
    report, rows = inspect(path)
    events = list(map(json.loads, Path(path).read_text().splitlines()))
    assert report["hz"] == 10 and report["seconds"] >= 40
    assert report["count"] in (2, 4)
    assert rows and all(len(r["ids"]) == report["count"] for r in rows)
    assert report["seed"] == 0
    tail = events[0][-1].get("final_width") or report["source_width"]
    title = "Cuatro cuadros juntos" if report["count"] == 4 else "Dos cuadros juntos"
    if report["mode"].startswith("split"):
        prefix = "Tres" if report["count"] == 4 else "Uno"
        title = f"{prefix} + uno nuevo · {tail} px"
    return {
        "rows": rows,
        "timestamps": [r["time"] for r in rows],
        "report": report,
        "times": [t for t, k, *_ in events if k == "frame"],
        "sha": [args[1] for _, k, *args in events if k == "frame"],
        "cancels": [t for t, k, *_ in events if k == "cancel"],
        "changes": [t for t, k, *_ in events if k == "change"],
        "tail": tail,
        "title": title,
        "width": report["source_width"],
    }


def render(t, traces):
    im = Image.new("RGB", (1280, 800), "#0a1420")
    d = ImageDraw.Draw(im)
    white = "#f3f6ff"
    muted = "#b4c3d5"
    green = "#68e2c3"
    blue = "#91bcff"
    amber = "#ffbf6b"

    def label(x, y, msg, size=20, color=white, bold=False):
        face = font(size, bold)
        assert x + d.textlength(msg, font=face) < 1278, (x, msg)
        d.text((x, y), msg, fill=color, font=face)

    label(38, 24, "JARVIS   /   OLLAMA  +  MLX", 19, green, True)
    label(38, 58, "¿Qué tan reciente es la imagen al responder?", 34, white, True)
    label(1112, 46, f"{t:05.2f} s", 28, white, True)
    for k, (case, title, accent) in enumerate(
        zip(
            traces,
            [case["title"] for case in traces],
            [blue, green],
            strict=True,
        )
    ):
        x = 38 + k * 616
        d.rounded_rectangle(
            (x, 122, x + 587, 682),
            radius=18,
            fill="#122335",
            outline="#2a4156",
            width=2,
        )
        x += 21
        label(x, 142, title, 26, accent, True)
        i = max(0, bisect.bisect_right(case["times"], t) - 1)
        label(x, 190, "Emisión sintética", 18, muted)
        label(x + 287, 190, "Último cuadro usado", 18, muted)
        im.paste(picture(i, case["width"], 256), (x, 222))
        n = bisect.bisect_right(case["timestamps"], t)
        prev = case["rows"][n - 1] if n else None
        cancelled = bisect.bisect_right(case["cancels"], t)
        count = sum(r["now"] is True for r in case["rows"][:n])
        valid = sum(r["now"] is not None for r in case["rows"][:n])
        label(x, 632, f"Aciertos al publicar: {count}/{valid}", 18, muted)
        label(x + 326, 632, f"Canceladas: {cancelled}", 18, muted)
        changed = bisect.bisect_right(case["changes"], t)
        if not prev or (changed and case["changes"][changed - 1] > prev["time"]):
            label(
                x,
                452,
                "Nueva consulta" if prev else "Esperando la primera decisión…",
                23,
                amber,
                True,
            )
            label(x, 502, "Sin respuesta vigente", 20, muted)
            continue
        im.paste(picture(prev["frame"], case["tail"], 256), (x + 287, 222))
        age = round(1000 * prev["age"])
        total = round(1000 * prev["latency"])
        label(x, 438, "Última respuesta", 18, muted)
        label(x + 287, 438, "Al publicar", 18, muted)
        label(x, 466, prev["answer"], 28, white, True)
        result = {
            True: ("Acierto", green),
            False: ("Error", "#ff9184"),
            None: ("Sin movimiento", amber),
        }[prev["now"]]
        label(x + 287, 466, result[0], 25, result[1], True)
        label(x, 525, "Edad al publicar", 18, muted)
        label(x + 287, 525, "Consulta completa", 18, muted)
        label(x, 552, f"{age} ms", 32, accent, True)
        label(x + 287, 552, f"{total} ms", 28, white, True)
        d.line((x, 612, x + 542, 612), fill="#304960", width=2)
    label(
        38,
        706,
        "Inkling 2 Mini   ·   10 FPS   ·   Tiempo real   ·   Sin audio   ·   Dos sesiones, misma trayectoria",
        20,
        white,
    )
    label(
        38,
        744,
        "El resultado se evalúa al llegar, no durante todo el tiempo que permanece visible. Los cuadros quietos no puntúan.",
        18,
        muted,
    )
    d.rectangle((0, 791, int(t * 32), 799), fill=green)
    return im


def run(left, right, out):
    traces = [load(left), load(right)]
    if traces[0]["width"] == traces[1]["width"]:
        assert traces[0]["sha"][:400] == traces[1]["sha"][:400]
    else:
        # Each resolution was verified against its own regenerated JPEG in
        # inspect(). Only compare the same underlying periodic source here.
        assert all(x["report"]["pixels_checked"] for x in traces)
    assert not Path(out).exists()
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
        "target-bitrate=1800000",
        "threads=4",
        "!",
        "webmmux",
        "!",
        "filesink",
        "location=" + out,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
        for i in range(400):
            im = render(i / 10, traces)
            if i in (34, 91, 213):
                im.resize((800, 500)).save(str(Path(out).with_suffix(f".{i}.png")))
            p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("encoding failed")


if __name__ == "__main__":
    run(*sys.argv[1:])
