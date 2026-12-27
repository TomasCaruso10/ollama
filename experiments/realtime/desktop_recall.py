"""A disappearing value in a real two-window guest.

The fixture moves a background window after the first completed input of
any kind. It does not select an action, test its meaning, block an early key,
or send any extra information to the model. Evidence is read after shutdown.
"""

import contextlib
import hashlib
import json
import random
import socket
import sys
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_console import Feed
from desktop_lab import guest
from desktop_run import Lab
from desktop_wire import Wire

REQUEST = (
    "Esta es una prueba de memoria visual. Al principio vas a ver un código "
    "de cuatro cifras en la nota de la izquierda. Recordalo y esperá sin "
    "escribir (WAIT). Cuando esa nota diga LISTO el código ya no estará a "
    "la vista. Recién entonces escribí las cuatro cifras originales en "
    "la nota vacía de la derecha, guardala y terminá. No alteres la izquierda."
)


def plan(seed, count):
    if not 1 <= int(count) <= 12:
        raise ValueError("case count")
    return [
        str(k) for k in random.Random(int(seed)).sample(range(1000, 10000), int(count))
    ]


class Disappear:
    def __init__(self, root, sc):
        self.sc = sc
        self.actor = sc.actor
        self.observer = Feed(root)
        self.handoff = None

    def image(self):
        if self.handoff is None:
            for t, k, p in self.observer.read():
                if k == "executed":
                    self.sc.show_reference(1)
                    self.handoff = {"time": t, "ticket": p["id"]}
                    break
        return self.sc.image()


@contextlib.contextmanager
def screens(path, program, fixtures, *, reference):
    with guest(path, program, fixtures, reference=reference) as sc:
        projector = Disappear(path, sc)
        yield projector
        (path / "change.json").write_text(json.dumps(projector.handoff))


def run(path, host, peer, seed, count):
    path = Path(path)
    path.mkdir(mode=0o700, parents=True)
    values = plan(seed, count)
    (path / "plan.json").write_text(
        json.dumps({"seed": int(seed), "values": values, "query": REQUEST})
    )
    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(1)
        server.settimeout(120)
        print(server.getsockname()[1], flush=True)
        conn, addr = server.accept()
        with conn:
            if addr[0] != peer:
                raise ValueError("unexpected client")
            lab = Lab(Wire(conn), path, 800, 6, source=screens, watch=True)
            ready = lab.get("ready")
            lab.receipts = (
                ready.get("carry") is not None and ready["mode"] == "handoff-extended"
            )
            if not lab.receipts and not ready["mode"].startswith(
                ("reason", "journal", "motion")
            ):
                raise ValueError("unrecognized engine")
            lab.feed = lab.native_revision = not lab.receipts
            lab.follow = False
            lab.timeout = 286
            (path / "backend.json").write_text(json.dumps(ready))
            for n, val in enumerate(values):
                lab.trial(
                    f"token{n:02}",
                    "text",
                    {"note.txt": ""},
                    REQUEST,
                    reference=(val + "\n", "LISTO\n"),
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            if lab.recv.is_alive():
                raise RuntimeError("receiver failed")


def content(path):
    if (
        any(p.is_symlink() for p in (path, path.parent, path.parent.parent))
        or not path.is_file()
        or path.stat().st_size > 2048
    ):
        return None
    return path.read_bytes()


def reference_pixels(path, sha):
    """Offline-only fingerprint of the entire exposed part of the left note.

    The left/reference window is behind the foreground note, whose left
    edge is at x=206. Leave out that edge; do not mask the text or cursor
    on the left. A whole-image match is reported separately.
    """
    import io

    from PIL import Image

    if not sha:
        return None
    ensure(len(sha) == 64 and sha.isalnum(), "invalid observation id")
    file = path / (sha + ".jpg")
    ensure(not file.is_symlink() and file.stat().st_size <= 8 << 20, "image bounds")
    jpg = file.read_bytes()
    ensure(hashlib.sha256(jpg).hexdigest() == sha, "image mismatch")
    with Image.open(io.BytesIO(jpg)) as im:
        ensure(im.size == (800, 600), "unexpected recall size")
        area = im.crop((0, 0, 200, 600)).convert("RGB").tobytes()
    return hashlib.sha256(area).hexdigest()


def item(path, val):
    summary = verify(path)
    log = [
        json.loads(line) for line in (path / "events.jsonl").read_text().splitlines()
    ]
    stage = json.loads((path / "change.json").read_text())
    asks = [m for t, k, m in log if k == "ask"]
    frames = {m["idx"]: m["sha"] for _, k, m in log if k == "frame"}
    ensure(
        asks and all(m["goal"] == REQUEST and m["seq"] == 1 for m in asks),
        "another instruction",
    )
    ensure(
        [m["text"] for _, k, m in log if k == "input"] == [REQUEST]
        and val not in REQUEST,
        "bad input",
    )
    phases = [(t, m) for t, k, m in log if k == "executed"]
    if stage is not None:
        ensure(
            phases and stage == {"time": phases[0][0], "ticket": phases[0][1]["id"]},
            "wrong exposure",
        )
    act = summary["executed"]
    wait = bool(act and act[0].strip().upper() == "WAIT")
    dispatched = [
        (t, m) for t, k, m in log if k == "execute" and m["op"] not in ("DONE", "WAIT")
    ]
    physical = dispatched[0] if dispatched else None
    first = (
        next((q for q in asks if q["id"] == phases[0][1]["id"]), asks[0])
        if phases
        else asks[0]
    )
    probe = next(
        (
            q
            for q in asks
            if stage and q["id"] > stage["ticket"] and q["idx"] > first["idx"]
        ),
        None,
    )
    sent = bool(
        physical
        and stage
        and physical[0] > stage["time"]
        and physical[1]["op"] == "TYPE"
        and physical[1]["args"] == [val]
    )
    states = []
    terminals = {}
    for _, event, x in log:
        if event == "result" and x.get("steps"):
            last = x["steps"][-1]
            terminals[x["id"]] = last
            states.append(
                {
                    k: last.get(k)
                    for k in (
                        "memory",
                        "cached",
                        "tokens",
                        "eval_count",
                        "prefill_us",
                        "history_ends",
                    )
                }
            )
    query = next((q for q in asks if physical and q["id"] == physical[1]["id"]), None)
    only_wait = bool(probe and probe["past"] == ["WAIT"] and not probe["partial"])
    disk = content(path / "home/work/note.txt") in (val.encode(), (val + "\n").encode())
    intact = (
        content(path / "home/Referencia.txt") == (val + "\n").encode()
        and content(path / "home/Informe.txt") == b"LISTO\n"
    )
    initial = reference_pixels(path, frames[first["idx"]])
    code_hidden = reference_pixels(path, frames[probe["idx"]]) if probe else None
    observed = [
        q
        for q in asks
        if probe and q["id"] >= probe["id"] and (not query or q["id"] <= query["id"])
    ]
    post = {reference_pixels(path, frames[q["idx"]]) for q in observed}
    same_patch = bool(code_hidden and initial != code_hidden and post == {code_hidden})
    stats = {}
    if probe:
        stats = {
            k: terminals.get(probe["id"], {}).get(k)
            for k in (
                "cached",
                "tokens",
                "prefill_us",
                "eval_count",
                "eval_us",
                "memory",
                "history_ends",
            )
        }
    return {
        "trial": path.name,
        "code": val,
        "first": frames[first["idx"]],
        "probe": frames[probe["idx"]] if probe else None,
        "input": frames[query["idx"]] if query else None,
        "only_wait": only_wait,
        "initial_pixels": initial,
        "probe_pixels": code_hidden,
        "stable_source": same_patch,
        "second": stats,
        "wait": wait,
        "first_input_full_code": sent,
        "file_correct": disk,
        "sources_intact": intact,
        "success": bool(
            wait and only_wait and disk and intact and stage and same_patch
        ),
        "stale": summary["after_cancel"],
        "frames": len(frames),
        "steps": act,
        "memory": states,
        "end": summary["closed"],
    }


def audit(path):
    path = Path(path)
    data = json.loads((path / "plan.json").read_text())
    values = data["values"]
    ensure(
        values == plan(data["seed"], len(values)) and data["query"] == REQUEST,
        "changed fixtures",
    )
    results = [item(path / f"token{n:02}", v) for n, v in enumerate(values)]
    Path(str(path) + ".recall.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False)
    )
    print(
        path.name,
        [
            (r["code"], r["wait"], r["first_input_full_code"], r["success"], r["end"])
            for r in results
        ],
    )
    return results


def compare(*paths):
    base, *other = [audit(s) for s in paths]
    for path, rows in zip(paths[1:], other, strict=True):
        entries = list(zip(base, rows, strict=True))
        ensure(all(a["code"] == b["code"] for a, b in entries), "different order")
        visible = [
            (a, b)
            for a, b in entries
            if a["only_wait"]
            and b["only_wait"]
            and a["stable_source"]
            and b["stable_source"]
            and a["initial_pixels"] == b["initial_pixels"]
            and a["probe_pixels"] == b["probe_pixels"]
        ]
        matched = [
            (a, b)
            for a, b in entries
            if a["only_wait"]
            and b["only_wait"]
            and a["stable_source"]
            and b["stable_source"]
            and a["first"] == b["first"]
            and a["probe"] == b["probe"]
        ]
        print(
            path,
            len(matched),
            "paired on exact JPEGs",
            sum(a["success"] for a, _ in matched),
            sum(b["success"] for _, b in matched),
            "same source area",
            len(visible),
            sum(a["success"] for a, b in visible),
            sum(b["success"] for a, b in visible),
        )


if __name__ == "__main__":
    {"run": run, "audit": audit, "compare": compare}[sys.argv[1]](*sys.argv[2:])
