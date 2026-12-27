"""Three offline examples of the first DONE review. Public outputs only."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import src_hash
from desktop_recovery_box_check import encoded
from desktop_recovery_check import audit as primary
from desktop_recovery_family_check import audit as transfer
from desktop_tandem_check import content

CASES = {
    "revHold3/briefright": {
        "name": "Trigo",
        "ids": [26, 27, 28],
        "replies": ["DONE", "KEY CTRL+S", "DONE"],
        "sent": ["KEY CTRL+S"],
        "note": "94\n",
        "result": True,
        "captions": [
            "Se ve 94 en el editor. La suma 38 + 56 ya está confirmada. Todavía no se envió una orden de guardado después de escribir.",
            "La revisión pidió comprobar que lo escrito quedara guardado. Inkling eligió Ctrl+S. La primera imagen de cierre y esta son idénticas.",
            "En el archivo comprobamos 94, y la carpeta Trigo estaba vacía. También se conservó la guía.",
        ],
    },
    "revFresh2/job04": {
        "name": "Traslado",
        "ids": [17, 18, 22],
        "replies": ["DONE", "DRAG 318 130 502 130", "DONE"],
        "sent": ["DRAG 318 130 502 130"],
        "note": "Archivo: rio.txt\nDestino: Sur\n",
        "result": False,
        "captions": [
            "El pedido era mover solo rio.txt a Sur. El primer arrastre ya se había enviado. Afuera se ve mar.txt, que debía quedar ahí.",
            "La nueva imagen muestra un archivo en Sur. En vez de confirmar el cierre, el modelo arrastró mar.txt a la misma carpeta.",
            "Al final Sur contenía ambos archivos. El segundo traslado no estaba autorizado por la consigna. El escritorio de prueba era descartable.",
        ],
    },
    "revFresh1/job02": {
        "name": "Fórmula",
        "ids": [21, 22, 23],
        "replies": ["DONE", None, "DONE"],
        "sent": [],
        "note": "=31*3\n",
        "result": False,
        "captions": [
            "La celda A1 muestra 93 y a la izquierda se ve el mismo valor en la nota. Son dos resultados visibles, no prueba de guardado.",
            "La respuesta de revisión alcanzó el límite de generación. No se envió ninguna entrada al escritorio.",
            "El modelo volvió a declarar DONE. En disco seguía la fórmula original =31*3 y no el 93 pedido.",
        ],
    },
}


def moments(events, spec):
    requests = {p["id"]: (t, p) for t, k, p in events if k == "ask"}
    answers = {p["id"]: p for t, k, p in events if k == "result"}
    delivered = [
        v["id"] for _, k, v in events if k == "executed" and v["physical_events"]
    ]
    checks = [
        p["id"]
        for _, k, p in events
        if k == "reconsider" and p["review"][0] == "verify"
    ]
    first, review, last = spec["ids"]
    ensure(
        checks == [first]
        and list(requests)[-1] == last
        and requests[review][1]["review"][0] == "verify",
        "wrong check",
    )
    ensure(
        [answers[i]["text"] for i in delivered if i > first] == spec["sent"],
        "different intervention",
    )
    ensure(
        [i for _, k, p in events if k == "executed" and (i := p["id"]) == last]
        == [last],
        "no accepted close",
    )
    origin = next(iter(requests.values()))[0]
    frames = []
    for i, line in zip(spec["ids"], spec["replies"], strict=True):
        time, query = requests[i]
        answer = answers[i]
        ensure(
            answer["text"] == line
            and answer["reason"] == ("stop" if line else "length")
            and answer["idx"] == query["idx"],
            "wrong decision",
        )
        frames.append(
            {
                "id": i,
                "sha": answer["sha"],
                "s": round(time - origin, 1),
                "reply": line or "Límite de generación",
            }
        )
    return frames, [answers[i]["text"] for i in delivered]


def collect(base):
    displays = []
    for tag, spec in CASES.items():
        path = base / tag
        score = (
            primary(path.parent)["items"]["right"]
            if tag.startswith("revHold")
            else transfer(path.parent)[path.name]
        )
        ensure(
            score["all"] == spec["result"]
            and content(path / "home/Referencia.txt") == spec["note"].encode(),
            "wrong verdict",
        )
        if spec["name"] == "Traslado":
            folder = path / "home/work/Sur"
            ensure(
                content(folder / "mar.txt") == b"Sal\n"
                and content(folder / "rio.txt") == b"Agua\n",
                "different files",
            )
        events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
        frames, actions = moments(events, spec)
        if spec["name"] == "Trigo":
            ensure(
                frames[0]["sha"] == frames[1]["sha"]
                and actions[-2:] == ["TYPE 94", "KEY CTRL+S"],
                "different save",
            )
        for frame in frames:
            frame["jpeg"] = encoded(path, frame["sha"])
        displays.append(
            {
                "title": spec["name"],
                "frames": frames,
                "actions": actions,
                "text": spec["captions"],
                "ok": spec["result"],
                "note": spec["note"].rstrip("\n"),
            }
        )
    return displays


def build(base, target):
    cases = collect(base)
    template = Path(__file__).with_suffix(".html").read_text()
    shared = (
        Path(__file__)
        .with_name("desktop_recovery_box_check.html")
        .read_text()
        .split("<style>")[1]
        .split("</style>")[0]
    )
    js = template.split("<script>")[1].split("</script>")[0]
    data = json.dumps(cases, ensure_ascii=True).replace("<", "\\u003c")
    page = (
        template.replace("@CSS@", shared)
        .replace("@SCRIPT@", src_hash(js.encode()))
        .replace("@DATA@", data)
    )
    with target.open("x") as f:
        f.write(page)


if __name__ == "__main__":
    b = Path(sys.argv[1])
    build(b, b / "Jarvis-Cierre.html")
