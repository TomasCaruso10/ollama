"""Create or verify the offline evidence kit. No browser or network required."""

import base64
import hashlib
import io
import itertools
import json
import re
import sys
import zipfile
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import capture, src_hash

PLAYERS = {
    "Jarvis-encargo": ("Jarvis-encargo", 2),
    "Jarvis-reserva": ("Jarvis-reserva", 4),
    "Jarvis-cinco-tareas": ("Cinco-reservadas", 7),
    "Jarvis-cambio-visual": ("Cambio-visual", 6),
    "Jarvis-relevo": ("Jarvis-relevo-v1", 12),
    "Jarvis-documentos": ("Jarvis-documentos", 8),
    "Jarvis-fases-mar": ("Jarvis-fases-mar", 8),
    "Jarvis-fases-sol": ("Jarvis-fases-sol", 8),
    "Jarvis-doble-freno": ("Jarvis-doble-freno", 4),
    "Jarvis-arrastres": ("Jarvis-arrastres", 18),
    "Jarvis-guardado": ("Jarvis-guardado", 2),
}
MOVIES = {
    "Jarvis-60s.webm": "a8ae1caca0d345f755f98916322706c5bff5b2ee1a07f79bcc06f50ce8997a2b",
    "Jarvis-una-orden.webm": "0d50afac650e2ab982f5c95089a1474928c0d1ccd0dc979b709f0ccb3afdd8d7",
    "Jarvis-freno.webm": "67fe5c495a2bae66683e791ab7375739b5e7e6ef56a2e5fd6a522e176980a3c5",
}
TEXTS = {
    "Informe-Jarvis.md": "INFORME_ESCRITORIO.md",
    "Voz-y-vision.md": "AV_CANDIDATOS.md",
    "Inicio.html": "desktop_showcase.html",
}
SUMS = "SHA256SUMS.txt"
CROSS = "Jarvis-cursor.html"
CROSS_HASH = "ef7e0d7010cf2a792c115f1ae220c718aeda0eeedb9c820e16c189cde5e9f43b"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack(pool):
    images = {}
    for key, source in pool.items():
        if isinstance(source, list):
            old, left, right, middle = source
            prev = images[old]
            ensure(
                type(left) is int
                and type(right) is int
                and min(left, right) >= 0
                and left + right <= len(prev),
                "invalid JPEG splice",
            )
            data = (
                prev[:left]
                + base64.b64decode(middle, validate=True)
                + prev[len(prev) - right :]
            )
        else:
            data = base64.b64decode(source, validate=True)
        ensure(key == digest(data), "mismatched picture")
        images[key] = data
    return images


def verify_page(page, n, *, records=None):
    text = page.decode()
    marker = '<script type="application/json" id="records">'
    ensure(
        text.count(marker) == 1
        and text.count("<script>") == 1
        and text.count("</script>") == 2,
        "page framing",
    )
    js = text.split("<script>", 1)[1].split("</script>", 1)[0].encode()
    ensure(
        "script-src 'sha256-" + src_hash(js) + "'" in text
        and "default-src 'none'" in text,
        "CSP",
    )
    data = json.loads(text.split(marker, 1)[1].split("</script>", 1)[0])
    images = unpack(data["pool"])
    cases = data["cases"]
    ensure(
        len(cases) == n and len({c["fingerprint"] for c in cases}) == n,
        "missing or repeated trial",
    )
    used = set()
    for c in cases:
        frames = c["frames"]
        ensure(
            frames and all(a[0] <= b[0] for a, b in itertools.pairwise(frames)),
            "frame order",
        )
        used.update(row[2] for row in frames)
        ensure(
            len({e[1] for e in frames}) == len(frames) and c["dropped"] == 0,
            "incomplete or stale",
        )
    ensure(used == images.keys(), "wrong set of frames")
    if records:
        base, name = records
        manifest = json.loads((base / (name + ".manifest.json")).read_text())
        pool = {}
        expected = [capture(base, x, pool) for x in manifest]
        ensure(cases == expected, "replay disagrees with logged outcomes or timing")
        ensure(unpack(pool) == images, "different source images")
    return len(cases), len(images), sum(len(c["frames"]) for c in cases)


def gather(base):
    base = Path(base)
    items = {}
    for title, (source, n) in PLAYERS.items():
        path = base / (source + ".html")
        raw = path.read_bytes()
        print(title, verify_page(raw, n, records=(base, source)))
        items[title + ".html"] = raw
    for name, sha in MOVIES.items():
        raw = (base / name).read_bytes()
        ensure(digest(raw) == sha, "changed movie " + name)
        items[name] = raw
    for dest, src in TEXTS.items():
        items[dest] = Path(__file__).with_name(src).read_bytes()
    items[CROSS] = (base / CROSS).read_bytes()
    ensure(digest(items[CROSS]) == CROSS_HASH, "wrong crossed replay")
    links = re.findall('href="([^"]+)"', items["Inicio.html"].decode())
    ensure(set(links) == (set(items) - {"Inicio.html"} | {SUMS}), "incomplete index")
    return items


def sums(items):
    return "".join(
        digest(raw) + "  " + k + "\n" for k, raw in sorted(items.items())
    ).encode()


def zipped(items):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as f:
        for key, raw in (items | {SUMS: sums(items)}).items():
            ensure(re.fullmatch("[A-Za-z0-9_-]+[.][a-z0-9]+", key), "bad filename")
            info = zipfile.ZipInfo(key, (2026, 12, 25, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            f.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=7)
    return buffer.getvalue()


def inspect_zip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as f:
        keys = [v + ".html" for v in PLAYERS] + list(MOVIES) + list(TEXTS) + [CROSS]
        ensure(sorted(f.namelist()) == sorted([*keys, SUMS]), "unexpected member")
        ensure(
            all(0 < i.file_size < 24 * 1024**2 for i in f.infolist()), "unexpected size"
        )
        items = {key: f.read(key) for key in keys}
        ensure(sums(items) == f.read(SUMS), "checksum mismatch")
        ensure(digest(items[CROSS]) == CROSS_HASH, "wrong crossed replay")
        for key, sha in MOVIES.items():
            ensure(digest(items[key]) == sha, "wrong movie")
        for title, (_, n) in PLAYERS.items():
            verify_page(items[title + ".html"], n)
    return items


def deliver(base, target):
    items = gather(base)
    data = zipped(items)
    ensure(items == inspect_zip(data), "elements changed")
    with Path(target).open("xb") as out:
        out.write(data)
    print(len(data), digest(data))


def check(target):
    data = Path(target).read_bytes()
    print(len(inspect_zip(data)), len(data), digest(data))


if __name__ == "__main__":
    {"deliver": deliver, "check": check}[sys.argv[1]](*sys.argv[2:])
