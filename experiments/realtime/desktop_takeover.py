"""Post-run check on the shared Ubuntu monotonic clock, no input.

Measure from requesting synthetic motion in the outside Xvfb. This is
neither human reaction time nor a measurement of GPU drain or display lag.
"""

import hashlib
import json
import math
import re
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_console_trial import NEW, OLD


def one(items):
    ensure(len(items) == 1, "missing or ambiguous evidence")
    return items[0]


def inspect(rows, panel):
    start = one([p["monotonic_origin"] for _, k, p in rows if k == "goal"])
    motion = one([p for _, k, p in panel if k == "motion"])
    sent = motion["stamp"] - start
    ensure(
        0 <= sent and math.isfinite(sent) and motion["stamp"] <= motion["ack"],
        "clock mismatch",
    )
    ensure(not any(k == "abort" for _, k, p in panel), "mixed trigger")
    entries = [p for _, k, p in rows if k == "input"]
    ensure(
        all(p["received"] <= t + 1e-6 for t, k, p in rows if k == "input"),
        "input from future",
    )
    a = [p for p in entries if p["kind"] == "commit"]
    ensure([p["text"] for p in a] == [OLD, NEW], "unexpected instructions")
    old, new = a
    blank = one(
        [
            p
            for p in entries
            if old["seq"] < p["seq"] < new["seq"]
            and p["kind"] == "draft"
            and not p["text"]
        ]
    )
    stop = blank["received"]
    ensure(
        blank["seq"] == old["seq"] + 1
        and old["received"] < sent <= stop < new["received"],
        "no monotonic pause",
    )
    fired = []
    for t, k, p in rows:
        if k in ("executed", "interrupted") and p["physical_events"]:
            ensure(
                0 <= p["first_press"] <= p["last_press"] <= t + 1e-6,
                "unbounded gesture",
            )
            if p["seq"] == old["seq"]:
                ensure(p["last_press"] <= stop, "input after local revocation")
                fired.append(p)
            else:
                ensure(
                    p["seq"] == new["seq"] and p["first_press"] >= new["received"],
                    "unsolicited input",
                )
    last = max([p["last_press"] for p in fired], default=None)
    partial = [
        p["characters_sent"]
        for _, k, p in rows
        if k == "interrupted" and p["seq"] == old["seq"]
    ]
    pressed = sum(p["physical_events"] for p in fired)
    waiting = [
        p["id"]
        for t, k, p in rows
        if k == "revision" and p["reason"] == "text" and sent <= t < new["received"]
    ]
    pre = [t for t, k, p in rows if k == "ask" and old["received"] <= t < sent]
    after = [t for t, k, p in rows if k == "ask" and t >= new["received"]]
    ensure(pre and after, "no old or replacement inference")
    ensure(
        not any(k == "ask" and stop < t < new["received"] for t, k, p in rows),
        "inference resumed without commit",
    )

    def ms(s):
        return round(1000 * s, 3)

    return {
        "requested": motion["requested"],
        "trigger": motion["value"],
        "sent": sent,
        "withdrawn": stop,
        "withdraw_ms": ms(stop - sent),
        "commit_gap_ms": ms(new["received"] - stop),
        "previous_presses": pressed,
        "previous_last_ms": None if last is None else ms(last - sent),
        "interrupted_characters": partial,
        "ids_withdrawn": waiting,
        "frames_paused": sum(
            k == "frame" and stop <= t < new["received"] for t, k, p in rows
        ),
        "replacement_wait_ms": ms(min(after) - new["received"]),
    }


def audit(path):
    root = Path(path)
    verify(root / "live")
    inputs = [
        root / "live" / "events.jsonl",
        Path(str(root) + ".panel") / "panel.jsonl",
    ]
    logs = [f.read_bytes() for f in inputs]
    result = inspect(*[[json.loads(s) for s in log.splitlines()] for log in logs])
    result["sources"] = [hashlib.sha256(log).hexdigest() for log in logs]
    (root / "takeover.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    return result


def window(panel):
    """Twelve seconds at 10 Hz, always use the most recent *past* capture."""
    trigger = one([t for t, k, p in panel if k == "motion"])
    frames = [p for _, k, p in panel if k == "panel"]
    ensure(
        all(
            f["idx"] == i + 1
            and re.fullmatch(r"[a-f0-9]{64}", f["sha"])
            and math.isfinite(f["at"])
            and (not i or f["at"] >= frames[i - 1]["at"])
            for i, f in enumerate(frames)
        ),
        "invalid operator frames",
    )
    ensure(
        frames and frames[0]["at"] <= trigger - 4 and frames[-1]["at"] >= trigger + 7.9,
        "insufficient time coverage",
    )
    pos = 0
    for n in range(-40, 80):
        t = trigger + n / 10
        while pos + 1 < len(frames) and frames[pos + 1]["at"] <= t:
            pos += 1
        yield n / 10, frames[pos]


def read_view(path, item):
    key = item["sha"]
    ensure(re.fullmatch(r"[a-f0-9]{64}", key), "invalid panel view")
    image = path / (key + ".png")
    ensure(
        not image.is_symlink()
        and image.is_file()
        and image.stat().st_size <= (8 << 20),
        "missing panel view",
    )
    blob = image.read_bytes()
    ensure(hashlib.sha256(blob).hexdigest() == item.get("png"), "unverified panel PNG")
    return blob


def panel_frames(root):
    """Offline movie from the outside Xvfb. No synthesized desktop states."""
    import io

    from PIL import Image, ImageDraw

    from demo import font
    from desktop_recall import content

    report = json.loads((root / "takeover.json").read_text())
    ensure(report == audit(root), "withdrawal evidence changed")
    meta = json.loads((root / "backend.json").read_text())
    ensure(meta["backend"] == "Inkling" and report["trigger"] == "type", "wrong sample")
    saved = content(root / "live/home/work/note.txt") in (b"Lago 41", b"Lago 41\n")
    path = Path(str(root) + ".panel")
    panel = [json.loads(s) for s in (path / "panel.jsonl").read_text().splitlines()]
    cue = one(report["interrupted_characters"])
    style = font(17, True)
    small = font(15, False)
    for offset, item in window(panel):
        with Image.open(io.BytesIO(read_view(path, item))) as shot:
            ensure(
                shot.mode == "RGB"
                and shot.size == (1280, 800)
                and shot.format == "PNG",
                "operator screen not verified",
            )
            composed = Image.new("RGB", (1280, 800), "#101823")
            # Keep the complete preview window at 1:1. The remaining black
            # Xvfb margins are used for the separate audit line.
            ensure(
                shot.crop((1134, 0, 1280, 800)).getbbox() is None
                and shot.crop((0, 745, 1134, 800)).getbbox() is None,
                "panel crop",
            )
            composed.paste(shot.crop((0, 0, 1134, 745)), (73, 0))
        draw = ImageDraw.Draw(composed)
        color = "#5bebd3" if offset < 0 else "#ffc090"
        draw.line((74, 746, 1206, 746), fill="#304558", width=1)
        label = (
            "Antes del gesto"
            if offset < 0
            else f"Puntero simulado  ·  corte tras {cue} caracteres"
        )
        draw.text((90, 754), f"{offset:+.1f} s     {label}", font=style, fill=color)
        draw.text(
            (90, 776),
            f"Inkling 2 Mini   /   {meta['mode']}    ·    1×    ·    Tiempo respecto del gesto en el panel",
            font=small,
            fill="#b9cdda",
        )
        outcome = "sí" if saved else "no"
        draw.text(
            (1185, 754),
            f"¿Se guardó «Lago 41» al final?   {outcome}",
            font=style,
            anchor="ra",
            fill="#e8f4ff",
        )
        draw.text(
            (1185, 776),
            "Verificación posterior del archivo",
            font=small,
            anchor="ra",
            fill="#b9cdda",
        )
        yield composed


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(Path(name).name, audit(name))
