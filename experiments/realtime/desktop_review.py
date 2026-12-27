"""Offline evidence review. Never imported by a provider or the action path."""

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from demo import font
from desktop_audit import verify

# These facts are examined only after the server has stopped. A manual visual
# review of the file manager is needed for initial left/right arrangement.
EXPECTED = {
    # Held out. Verify directory ordering on the *initial* frame as well.
    "receipt": {"note.txt": "Taller 36"},
    "workshop": {"aviso.txt": "Ruta azul", "Faro Azul": None},
    "sky": {"agua.txt": "Caja 33", "cielo.txt": "Base 91"},
    "note": {"note.txt": "Navidad 27"},
    "letter": {"note.txt": "Entregar el jueves"},
    "revise": {"note.txt": "Enero"},
    "folder": {"Nieve": None},
    "place": {"Bosque": None, "ruta.txt": "Sur"},
    "rename": {"lago.txt": "6", "sol.txt": "5"},
    "name": {"valle.txt": "28", "pasto.txt": "41"},
    "memo": {"note.txt": "Martes 12"},
    "directory": {"Sierra Sur": None, "mapa.txt": "Camino"},
    "retitle": {"rio.txt": "71", "pino.txt": "63"},
    "copya": {"note.txt": "Puerto 46"},
    "copyb": {"note.txt": "Valle 73"},
    "organizea": {"Oeste": None, "lago.txt": "Agua"},
    "organizeb": {"Norte": None, "lago.txt": "Agua"},
    "retaga": {"sol.txt": "36", "beta.txt": "48"},
    "retagb": {"alfa.txt": "36", "mar.txt": "48"},
}


def final_state(path):
    from desktop_cases import PAIRS

    if path.name in PAIRS:
        ref = path / "home" / "Referencia.txt"
        if (
            ref.parent.is_symlink()
            or ref.is_symlink()
            or not ref.is_file()
            or ref.stat().st_size > 128
            or ref.read_bytes() != PAIRS[path.name][4].encode()
        ):
            return False
    want = EXPECTED.get(path.name)
    if want is None:
        return None
    folder = path / "home" / "work"
    if folder.is_symlink() or folder.parent.is_symlink():
        raise ValueError("unexpected symlink")
    items = list(folder.iterdir())
    if any(p.is_symlink() for p in items):
        return False
    if set(want) != {p.name for p in items}:
        return False
    for p in items:
        if want[p.name] is None:
            if not p.is_dir() or any(p.iterdir()):
                return False
        elif (
            not p.is_file()
            or p.stat().st_size > 1024
            or p.read_bytes()
            not in (want[p.name].encode(), (want[p.name] + "\n").encode())
        ):
            return False
    return True


def review(base):
    info = []
    for p in sorted(base.glob("*/events.jsonl")):
        case = p.parent
        m = verify(case)
        m["files_ok"] = final_state(case)
        m["end_sha"] = hashlib.sha256((case / "final.png").read_bytes()).hexdigest()
        rows = [json.loads(line) for line in p.read_text().splitlines()]
        m["actions"] = [p.get("text") for t, k, p in rows if k == "result"]
        m["measure_s"] = rows[-1][0] - rows[0][0]
        m["undelivered"] = sum(k == "superseded" for t, k, p in rows)
        m["tokens"] = sum(len(r.get("steps", [])) for t, k, r in rows if k == "result")
        m["timeline_sha"] = hashlib.sha256(p.read_bytes()).hexdigest()
        info.append(m)
    return info


def contact(base, info, output):
    if not info:
        raise ValueError("empty run")
    panel = Image.new("RGB", (1200, 340 * ((len(info) + 2) // 3)), (14, 21, 35))
    d = ImageDraw.Draw(panel)
    for i, case in enumerate(info):
        x, y = 400 * (i % 3), 340 * (i // 3)
        status = case["files_ok"]
        key = case["case"]
        d.text(
            (x + 12, y + 8),
            f"{key}  ·  {case['closed']}  ·  {status if status is not None else 'visual'}",
            font=font(15, True),
            fill="white",
        )
        pic = Image.open(base / key / "final.png").convert("RGB")
        panel.paste(pic.resize((396, 297), Image.Resampling.LANCZOS), (x + 2, y + 35))
    panel.save(output)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        base = Path(name)
        result = review(base)
        Path(str(base) + ".review.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False)
        )
        contact(base, result, str(base) + ".status.png")
        print(base.name, [(r["case"], r["files_ok"], r["closed"]) for r in result])
