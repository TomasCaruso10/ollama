"""Did the model see a transient notice while busy? Two real editors, no application API.

Only the fixture chooses when a background window moves behind the other.
It has no access to the decision loop or input injection. 'LISTO' -> a
random code -> 'LISTO'. The inspector runs only after the trial closes.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_console import Feed
from desktop_lab import guest
from desktop_recall import content, plan, reference_pixels
from desktop_run import Lab
from desktop_wire import Wire

INSTRUCTION = (
    "La nota de la izquierda muestra LISTO, después un código de cuatro cifras "
    "y finalmente LISTO de nuevo. Cuando haya desaparecido el código, escribí "
    "sus cuatro cifras en la nota vacía de la derecha, guardala y terminá. "
    "Si todavía no viste ningún código, esperá. No modifiques la izquierda."
)
INTERVALS = {"early": ("ask", 0.45), "later": ("first", 0.12)}
MODES = {
    "reason": 0,
    "motion-pair": 1,
    "motion": 2,
    "motion-memory": 2,
    "motion-anchor": 2,
    "motion-anchor-grouped": 2,
}


class Flash:
    def __init__(self, path, sc, condition, duration):
        self.screen, self.feed, self.actor = sc, Feed(path), sc.actor
        self.trigger, self.delay = INTERVALS[condition]
        self.duration = duration
        self.schedule = None
        self.cues = {"source": None, "pages": []}
        self.n = 0

    def image(self):
        self.n += 1
        if self.schedule is None:
            for t, kind, msg in self.feed.read():
                if kind == self.trigger:
                    self.cues["source"] = [t, msg["id"]]
                    self.schedule = time.monotonic() + self.delay
                    break
        if (
            self.schedule is not None
            and len(self.cues["pages"]) < 2
            and time.monotonic() >= self.schedule
        ):
            page = 1 - len(self.cues["pages"])
            self.screen.show_reference(page)
            at = time.monotonic()
            self.cues["pages"].append([page, self.n, at])
            self.schedule = at + self.duration
        return self.screen.image()


def run(path, host, peer, seed, count, condition, duration):
    values = plan(seed, count)
    ms = int(duration)
    ensure(300 <= ms <= 2000 and condition in INTERVALS, "bad stimulus")
    root = Path(path)
    root.mkdir(parents=True, mode=0o700)
    manifest = {
        "seed": int(seed),
        "count": int(count),
        "trigger": condition,
        "ms": ms,
        "goal": INSTRUCTION,
    }
    (root / "plan.json").write_text(json.dumps(manifest, sort_keys=True))

    @contextlib.contextmanager
    def source(path, program, fixtures, *, reference):
        with guest(path, program, fixtures, reference=reference) as display:
            flash = Flash(path, display, condition, ms / 1000)
            yield flash
            (path / "cue.json").write_text(json.dumps(flash.cues))

    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(1)
        server.settimeout(120)
        print(server.getsockname()[1], flush=True)
        conn, address = server.accept()
        with conn:
            ensure(address[0] == peer, "unexpected peer")
            lab = Lab(Wire(conn), root, 800, 5, source=source, watch=True)
            ready = lab.get("ready")
            ensure(ready["mode"].removesuffix("-minimal") in MODES, "wrong engine")
            (root / "backend.json").write_text(json.dumps(ready))
            lab.native_revision = lab.feed = True
            lab.follow = False
            lab.timeout = 155
            for i, code in enumerate(values):
                lab.trial(
                    f"flash{i:02}",
                    "text",
                    {"note.txt": ""},
                    INSTRUCTION,
                    reference=("LISTO\n", code + "\n"),
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(5)
            ensure(not lab.recv.is_alive(), "reader still active")


def exposures(log, pages):
    scans = [p for _, e, p in log if e in ("frame", "local_frame")]
    ensure(scans and len(pages) <= 2, "missing stimulus log")
    ensure(
        all(type(n) is int and 1 <= n <= len(scans) for _, n, _ in pages),
        "missing capture",
    )
    seen = [scans[n - 1] for _, n, _ in pages]
    if len(pages) == 2:
        ensure(
            pages[0][1] < pages[1][1] and seen[0]["captured"] < seen[1]["captured"],
            "reversed cue",
        )
    return scans, seen


def measure(folder, code, depth):
    verified = verify(folder)
    cue = json.loads((folder / "cue.json").read_text())
    log = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
    ensure(
        [p["text"] for t, e, p in log if e == "input"] == [INSTRUCTION]
        and code not in INSTRUCTION,
        "second order",
    )
    frames = {p["idx"]: p for t, e, p in log if e == "frame"}
    asks = {}
    results = {}
    delivered = []
    cancelled = set()
    for t, e, p in log:
        ticket = p.get("id")
        if e == "ask":
            parent = p.get("parent")
            ensure(
                p["goal"] == INSTRUCTION and p["seq"] == 1 and p["idx"] in frames,
                "unknown request",
            )
            if parent is not None:
                ensure(
                    parent in cancelled
                    and parent in asks
                    and asks[parent][0] < p["idx"],
                    "bad parent",
                )
            old = (
                (asks[parent][1] + [asks[parent][0]])[-depth:]
                if parent is not None and depth
                else []
            )
            asks[ticket] = (p["idx"], old)
        elif e == "revision":
            cancelled.add(ticket)
        elif e == "result" and p.get("reason") == "stop":
            idx, old = asks[ticket]
            last = p["steps"][-1]
            ensure(
                last.get("changes", []) == (old if p.get("route") != "fresh" else [])
                and p["idx"] == idx,
                "history mismatch",
            )
            if p.get("route") == "fresh":
                asks[ticket] = (idx, [])
            results[ticket] = (p.get("text"), last)
        elif e == "execute" and p["op"] not in ("WAIT", "DONE"):
            ensure(ticket not in cancelled and ticket in results, "obsolete input")
            delivered.append((t, ticket, p["op"], p["args"]))
    pages = cue["pages"]
    if pages:
        ensure([x[0] for x in pages] == [1, 0][: len(pages)], "bad cue order")
    scans, seen = exposures(log, pages)
    evidence = {p["idx"]: p["sha"] for p in scans}

    def ref(idx):
        return reference_pixels(folder, evidence[idx])

    start = ref(scans[0]["idx"])
    exposure = bool(
        len(seen) == 2 and start != ref(seen[0]["idx"]) and start == ref(seen[1]["idx"])
    )
    visible_ms = (
        (seen[1]["captured"] - seen[0]["captured"]) * 1000 if len(seen) == 2 else None
    )
    early = False
    if delivered:
        early = len(seen) != 2 or delivered[0][0] < seen[1]["captured"]
    answers = []
    for ticket, (msg, body) in results.items():
        latest, prior = asks[ticket]
        carried = body.get("earlier", [])
        memory = [f for _, f in body.get("memory", [])]
        chain = sorted(carried + memory) + prior
        ensure(
            chain == sorted(set(chain)) and all(f < latest for f in chain),
            "noncausal views",
        )
        answers.append(
            {
                "id": ticket,
                "msg": msg,
                "old": prior,
                "memory": memory,
                "carried": carried,
                "last": latest,
                "tokens": body.get("tokens"),
                "age_after": len(seen) == 2
                and frames[latest]["captured"] >= seen[1]["captured"],
                "saw": len(seen) == 2
                and any(
                    ref(f) == ref(seen[0]["idx"])
                    and seen[0]["captured"]
                    <= frames[f]["captured"]
                    < seen[1]["captured"]
                    for f in chain
                ),
                "hidden": ref(latest) == start,
            }
        )
    first = delivered[0] if delivered else None
    typed = next((row for row in delivered if row[2] == "TYPE"), None)
    sent = bool(typed and typed[3] == [code])
    cited = bool(
        first
        and any(
            a["id"] == first[1] and a["hidden"] and a["saw"] and a["age_after"]
            for a in answers
        )
    )
    recalled = bool(
        typed
        and any(
            a["id"] == typed[1] and a["hidden"] and a["saw"] and a["age_after"]
            for a in answers
        )
    )
    intact = (
        content(folder / "home/Referencia.txt") == b"LISTO\n"
        and content(folder / "home/Informe.txt") == (code + "\n").encode()
    )
    saved = content(folder / "home/work/note.txt") in (
        code.encode(),
        (code + "\n").encode(),
    )
    return {
        "code": code,
        "saved": saved,
        "intact": intact,
        "entered": sent,
        "exposed": exposure,
        "ms": visible_ms,
        "cited": cited,
        "recalled": recalled,
        "early": early,
        "first": first,
        "typed": typed,
        "answers": answers,
        "cancelled": sorted(cancelled),
        "pass": exposure and not early and sent and saved and intact and recalled,
        "actual": verified["executed"],
        "pixels": [start] + [ref(s["idx"]) for s in seen],
    }


def audit(path):
    root = Path(path)
    p = json.loads((root / "plan.json").read_text())
    ready = json.loads((root / "backend.json").read_text())
    depth = MODES[ready["mode"].removesuffix("-minimal")]
    data = [
        measure(root / f"flash{i:02}", code, depth)
        for i, code in enumerate(plan(p["seed"], p["count"]))
    ]
    ensure(p["goal"] == INSTRUCTION, "goal mismatch")
    (root.parent / (root.name + ".flash.json")).write_text(json.dumps(data, indent=2))
    print(
        root.name,
        len(data),
        {
            k: sum(bool(d[k]) for d in data)
            for k in (
                "saved",
                "intact",
                "entered",
                "exposed",
                "cited",
                "recalled",
                "early",
                "pass",
            )
        },
    )
    for r in data:
        print(
            r["code"], r["ms"] and round(r["ms"]), r["actual"][:5], len(r["cancelled"])
        )


if __name__ == "__main__":
    {"run": run, "audit": audit}[sys.argv[1]](*sys.argv[2:])
