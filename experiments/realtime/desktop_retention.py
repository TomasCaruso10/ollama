"""Isolate retention from typing, focus and saving. No actions are injected.

Ubuntu freezes real editor frames. The identical final JPEG is used in
each condition. Only the screen provider holds labels. On the Mac, the
ordinary public visual protocol receives an instruction and one frame at
a time. The experiment advances to the next screen only after the model
itself answers WAIT. Any other answer closes that attempt as a failure.
"""

import base64
import hashlib
import io
import json
import random
import statistics
import sys
import time
from collections import Counter
from contextlib import closing

from bench import OUT, ask, power, server
from desktop_reactive import turn_payload
from desktop_session import VisualSession
from direct import runnerport

QUESTION = (
    "Prueba de memoria. Recordá las cuatro cifras que aparezcan en la nota izquierda. "
    "Mientras no diga LISTO, respondé WAIT sin escribir. "
    "Cuando diga LISTO, respondé TYPE seguido de las cuatro cifras que recordás. "
    "El cursor ya está en la nota de la derecha."
)
MODES = {"without": 0, "rolling": 2, "resume": 2, "anchor": 2}
SIZE = [800, 600]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def insist(expr, reason):
    if not expr:
        raise ValueError(reason)


def make(name, seed="251279", count="12"):
    from desktop_lab import guest

    n = int(count)
    insist(2 <= n <= 24, "unbounded fixture")
    directory = OUT / "xmas" / name
    directory.mkdir(mode=0o700)
    views = {}

    def capture(target, text):
        with guest(
            directory / target,
            "text",
            {"note.txt": ""},
            reference=(text + "\n", "LISTO\n"),
        ) as screen:
            pixels = screen.image()
            insist(list(pixels.size) == SIZE, "wrong screen size")
            buf = io.BytesIO()
            pixels.save(buf, format="JPEG", quality=91)
            jpeg = buf.getvalue()
            k = digest(jpeg)
            insist(k not in views, "duplicated screen")
            views[k] = base64.b64encode(jpeg).decode()
            return k

    values = random.Random(int(seed)).sample(range(1000, 10000), n)
    labels = {}
    for i, value in enumerate(values):
        key = capture(f"shot{i:02}", str(value))
        labels[key] = str(value)
    wait = [capture(f"pause{i}", text) for i, text in enumerate(["Pausa", "..."])]
    end = capture("ready", "LISTO")
    public = {"views": views, "wait": wait, "ready": end, "starts": list(labels)}
    with (OUT / (name + ".input.json")).open("x") as f:
        json.dump(public, f)
    with (directory / "key.json").open("x") as f:
        json.dump({"seed": int(seed), "labels": labels, "ready": end}, f)
    print(n, len(views), digest((OUT / (name + ".input.json")).read_bytes()), end)


def samples(dataset, waits, modes, seed):
    insist(
        waits in (0, 1, 2)
        and modes
        and len(set(modes)) == len(modes)
        and set(modes) <= MODES.keys(),
        "bad control",
    )
    starts = dataset["starts"]
    keys = starts + dataset["wait"] + [dataset["ready"]]
    insist(
        len(set(keys)) == len(keys) == len(dataset["views"])
        and len(dataset["wait"]) == 2,
        "non-unique image",
    )
    for k in keys:
        insist(
            digest(base64.b64decode(dataset["views"][k], validate=True)) == k,
            "changed observation",
        )
    result = [
        (m, [s] + dataset["wait"][:waits] + [dataset["ready"]])
        for m in modes
        for s in starts
    ]
    random.Random(seed).shuffle(result)
    return result


def query(link, frame, sha, contents, mode, effort, past, scope):
    t0 = time.monotonic()
    expects_memory = bool(past) and mode != "without"
    q = {"size": SIZE, "goal": QUESTION, "past": past}
    payload = turn_payload(q, effort)
    if mode != "without":
        payload.update(depth=MODES[mode], scope=scope, after=frame - 1 if past else 0)
        if mode in ("resume", "anchor"):
            payload["partition"] = "history"
        if mode == "anchor":
            payload["anchor"] = True
    link.send("observe", frame=frame, payload={"jpeg": contents, "sha256": sha})
    link.send("next", id=frame, frame=frame, payload=payload)
    phase = 0
    steps = 0
    first = None
    while True:
        ev = link.receive()
        insist(ev.get("frame") == frame, "wrong request frame")
        kind = ev["event"]
        if phase == 0:
            insist(kind == "observed" and ev["sha256"] == sha, "receipt")
            phase = 1
            continue
        insist(ev.get("id") == frame, "wrong ticket")
        if phase == 1:
            insist(kind == "accepted", "no acceptance")
            phase = 2
            continue
        row = ev.get("body", {})
        insist(
            kind in ("step", "result") and row["step"] == steps and steps <= 36,
            "malformed response",
        )
        if first is None:
            first = time.monotonic() - t0
        if kind == "step":
            insist(not row["finish"] and "message" not in row, "provisional disclosure")
            steps += 1
            continue
        permitted = (
            "message",
            "memory",
            "history_ends",
            "cached",
            "tokens",
            "prefill_us",
            "eval_us",
            "eval_count",
            "finish",
            "eos",
        )
        reply = {k: row[k] for k in permitted if k in row}
        insist(
            row["finish"] in ("eos", "length")
            and row["eos"] == (row["finish"] == "eos"),
            "bad boundary",
        )
        insist(bool(row.get("memory")) == expects_memory, "wrong memory")
        return dict(
            reply, frame=frame, sha=sha, elapsed=time.monotonic() - t0, first=first
        )


def run(tag, binary, batch, waits, effort, *modes):
    insist("AC Power" in power(), "requires AC")
    raw = (OUT / (batch + ".input.json")).read_bytes()
    data = json.loads(raw)
    order = samples(data, int(waits), modes, 67352)
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as output,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        with closing(
            VisualSession(runnerport(tag), endpoint="converse", timeout=90)
        ) as link:
            for i, (m, seq) in enumerate(order):
                if i and not i % 8:
                    insist("AC Power" in power(), "lost power")
                trace = []
                past = []
                scope = f"stream-{i}"
                for j, k in enumerate(seq):
                    ticket = 5 * i + j + 1
                    turn = query(
                        link, ticket, k, data["views"][k], m, effort, past, scope
                    )
                    trace.append(turn)
                    if (
                        turn["finish"] != "eos"
                        or turn.get("message", "").strip().upper() != "WAIT"
                    ):
                        break
                    past.append(turn["message"])
                record = {
                    "rank": i,
                    "mode": m,
                    "frames": seq,
                    "turns": trace,
                    "binary": binary,
                    "effort": effort,
                    "source": digest(raw),
                    "goal": digest(QUESTION.encode()),
                }
                print(json.dumps(record), file=output, flush=True)
    print(tag, len(order))


def outcome(row, i, mode, seq, key):
    turns = row["turns"]
    insist(
        row["rank"] == i
        and mode == row["mode"]
        and row["frames"] == seq
        and 0 < len(turns) <= len(seq),
        "wrong design",
    )
    first = i * 5 + 1
    for j, t in enumerate(turns):
        indices = list(range(first, first + j))
        indices = indices[-2:] if mode != "without" else []
        if mode == "anchor" and j > 2:
            indices = [first, first + j - 1]
        insist(t.get("memory", []) == [[k, k] for k in indices], "misbound memory")
        insist(t["frame"] == first + j and t["sha"] == seq[j], "wrong stimulus")
        insist(
            0 <= t["cached"] <= t["tokens"] and 0 <= t["first"] <= t["elapsed"],
            "time/cache",
        )
        insist(
            t["eos"] == (t["finish"] == "eos") and t["finish"] in ("eos", "length"),
            "finish",
        )
        if j + 1 < len(turns):
            insist(
                t["eos"] and t.get("message", "").strip().upper() == "WAIT",
                "invented wait",
            )
    last = turns[-1]
    arrived = len(turns) == len(seq)
    label = key[seq[0]]
    return {
        "success": bool(
            arrived and last["eos"] and last.get("message") == "TYPE " + label
        ),
        "ready": arrived,
        "origin": seq[0],
        "last": last,
        "attempts": len(turns),
        "seconds": sum(t["elapsed"] for t in turns),
        "reply": last.get("message"),
        "label": label,
    }


def score(tag, batch, waits, effort, *modes):
    raw = (OUT / (batch + ".input.json")).read_bytes()
    data = json.loads(raw)
    folder = OUT / "xmas" / batch
    key = json.loads((folder / "key.json").read_text())
    n = len(data["starts"])
    values = random.Random(key["seed"]).sample(range(1000, 10000), n)
    for i, k in enumerate(data["starts"]):
        txt = (folder / f"shot{i:02}/home/Referencia.txt").read_text().strip()
        insist(key["labels"][k] == str(values[i]) == txt, "changed label")
    insist(
        key["ready"] == data["ready"]
        and (folder / "ready/home/Referencia.txt").read_text() == "LISTO\n",
        "wrong end",
    )
    rows = [
        json.loads(line) for line in (OUT / (tag + ".jsonl")).read_text().splitlines()
    ]
    grouping = {m: [] for m in modes}
    order = samples(data, int(waits), modes, 67352)
    insist(
        len(rows) == len(order) and len({r["binary"] for r in rows}) == 1,
        "incomplete or mixed binary",
    )
    for i, ((mode, seq), r) in enumerate(zip(order, rows, strict=True)):
        insist(
            r["source"] == digest(raw)
            and r["effort"] == effort
            and r["goal"] == digest(QUESTION.encode()),
            "changed input",
        )
        grouping[mode].append(outcome(r, i, mode, seq, key["labels"]))
    for mode, items in grouping.items():
        hits = [z["last"] for z in items if z["ready"]]

        def ms(field, scale=1e-3, hits=hits):
            return (
                round(statistics.median(z[field] * scale for z in hits), 1)
                if hits
                else None
            )

        print(
            mode,
            len(items),
            sum(z["success"] for z in items),
            "ready",
            len(hits),
            "hit",
            sum(z["cached"] > 0 for z in hits),
            "prefill",
            ms("prefill_us"),
            "total",
            ms("elapsed", 1e3),
            "end",
            dict(Counter(z["finish"] for z in hits)),
        )
    (OUT / "xmas" / (tag + ".retention.json")).write_text(
        json.dumps(grouping, indent=2)
    )


if __name__ == "__main__":
    {"make": make, "run": run, "score": score}[sys.argv[1]](*sys.argv[2:])
