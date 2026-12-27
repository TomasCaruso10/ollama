"""Paired continuous-text microbenchmark; not a measure of task completion.

The fixture only emits drafts and commits into the operator's text channel.
An action is never supplied here. Time to the first proposed physical input
is measured with a one-decision budget, including rejected or missing input.
"""

import json
import socket
import statistics
import sys
import threading
import time
from pathlib import Path

from desktop_audit import verify
from desktop_input import TextInput
from desktop_run import Lab
from desktop_wire import Wire

GOALS = (
    "Reemplazá todo el texto por Navidad 27 y guardá el archivo.",
    "Reemplazá todo el texto por Cielo y guardá el archivo.",
    "Quiero que la nota diga solamente Proyecto Sur. Guardá el documento.",
    "Poné Ensayo de guardado como único texto y guardá la nota.",
    "Cambiá todo el contenido a Viento Sur y guardá la nota actual.",
    "Necesito que cambies la nota para que solo diga 1228. Guardala.",
)


def schedule(goal):
    return [
        (0.0, "draft", goal[:4]),
        (0.15, "draft", goal[:10]),
        (0.32, "draft", goal[:19]),
        (1.47, "draft", goal[:23] + "XYZ"),
        (1.61, "draft", goal[:23]),
        (1.87, "draft", goal[:30]),
        (2.1, "draft", goal[:-10]),
        (2.35, "draft", goal),
        (3.75, "commit", goal),
    ]


def play(channel, file, goal, stop):
    deadline = time.monotonic() + 30
    while not file.is_file() or file.stat().st_size == 0:
        if stop.wait(0.025):
            return
        if time.monotonic() > deadline:
            channel.stop()
            return
    begin = time.monotonic() + 0.35
    for delay, kind, text in schedule(goal):
        if stop.wait(max(0, begin + delay - time.monotonic())):
            return
        channel.submit(kind, text)


def run(path, host, peer):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(1)
        server.settimeout(100)
        print(server.getsockname()[1], flush=True)
        sock, addr = server.accept()
        with sock:
            if addr[0] != peer:
                raise ValueError("wrong peer")
            lab = Lab(Wire(sock), path, 800, 1)
            ready = lab.get("ready")
            mode = ready["mode"]
            if mode not in (
                "follow-feed-lead",
                "follow-weave",
                "follow-warm",
                "follow-lens",
            ):
                raise ValueError("unmatched modes")
            lab.feed = lab.follow = True
            lab.stage_text = mode == "follow-weave"
            (path / "backend.json").write_text(json.dumps(ready))
            for n, goal in enumerate(GOALS):
                channel = TextInput()
                name = f"type{n}"
                done = threading.Event()
                worker = threading.Thread(
                    target=play,
                    args=(channel, path / name / "events.jsonl", goal, done),
                    daemon=True,
                )
                worker.start()
                try:
                    lab.trial(
                        name, "text", {"note.txt": "Borrador 27\n"}, "", channel=channel
                    )
                finally:
                    done.set()
                    worker.join(1)
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            if lab.recv.is_alive():
                raise RuntimeError("incomplete close")


def checks(path):
    path = Path(path)
    measurements = []
    for n, goal in enumerate(GOALS):
        root = path / f"type{n}"
        info = verify(root)
        log = [json.loads(l) for l in (root / "events.jsonl").read_text().splitlines()]
        entries = [e for _, k, e in log if k == "input"]
        planned = schedule(goal)
        if [(e["kind"], e["text"]) for e in entries] != [(k, g) for _, k, g in planned]:
            raise ValueError("missing text updates")
        first = entries[0]["received"]
        deviations = [
            abs(e["received"] - first - dt)
            for e, (dt, _, _) in zip(entries, planned, strict=True)
        ]
        start = entries[-1]["received"]
        if any(
            (k in ("execute", "ask", "first") and t < start)
            or (
                k in ("executed", "interrupted")
                and p.get("first_press") is not None
                and p["first_press"] < start
            )
            for t, k, p in log
        ):
            raise ValueError("draft issued input")
        press = next((p["first_press"] for _, k, p in log if k == "executed"), None)
        prep = next((p["prefill"] for _, k, p in log if k == "bound"), {})
        step = next(
            (p["steps"][0] for _, k, p in log if k == "result" and p.get("steps")), {}
        )
        previews = [e for _, k, p in log if k == "preview" for e in p["encodes"]]
        elapsed = round((press - start) * 1000, 2) if press else None
        measurements.append(
            {
                "case": n,
                "start_ms": elapsed,
                "drafts": info["drafts"],
                "primed": len(info["draft_prefill"]),
                "cancelled": info["draft_revoked"],
                "applied": info["executed"],
                "press": info["physical_events"],
                "committed_cache": prep.get("cached"),
                "raw": [
                    p.get("text") for _, k, p in log if k == "result" and p.get("steps")
                ],
                "frames_primed": sum("context" in r for r in previews),
                "first_cache": step.get("cached"),
                "first_tokens": step.get("tokens"),
                "first_eval_us": step.get("eval_us"),
                "committed_tokens": prep.get("tokens"),
                "prefill_us": prep.get("eval_us"),
                "max_drift_ms": round(max(deviations) * 1e3, 2),
                "stalls": info["stalls"],
            }
        )
    return measurements


def compare(a, b):
    old, new = checks(a), checks(b)
    for label, rows in [(a, old), (b, new)]:
        used = [r["start_ms"] for r in rows if r["start_ms"]]
        print(
            label,
            "n",
            len(used),
            "median",
            statistics.median(used) if used else None,
            "stalls",
            sum(r["stalls"] for r in rows),
            "preparations",
            sum(r["primed"] for r in rows),
            "max drift",
            max(r["max_drift_ms"] for r in rows),
        )
        Path(str(label) + ".burst.json").write_text(json.dumps(rows, indent=2))
    print(
        "same output",
        sum(x["raw"] == y["raw"] for x, y in zip(old, new, strict=True)),
    )
    for x, y in zip(old, new, strict=True):
        print(
            x["case"],
            x["raw"],
            y["raw"],
            x["start_ms"],
            y["start_ms"],
            x["first_cache"],
            y["first_cache"],
        )


if __name__ == "__main__":
    {"run": run, "compare": compare}[sys.argv[1]](*sys.argv[2:])
