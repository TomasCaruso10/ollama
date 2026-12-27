"""Ubuntu-only audit of current, preceding + current and repeated-current evidence."""

import json
import random
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint as digest
from desktop_recovery_box_check import encoded
from desktop_recovery_diagnostic import summary
from desktop_recovery_glance import BASE, sha
from desktop_recovery_readonly import VERSIONS, locked, logs, status
from desktop_reuse import fingerprint
from desktop_window import verify_window
from desktop_wire import Wire

TAGS = ("revGlance1", "revGlance2", "revGlance3")
PEER = "desktop_recovery_glance.py"
ORDER = "Screens are chronological. Only the last image is current.\n"


def sources():
    return {**BASE, PEER: digest(Path(__file__).with_name(PEER))}


def prepare(base, new=False):
    rows, source = locked(base)
    enriched = []
    starts = {}
    for name, label, rel, current, text in rows:
        asks, replies, _ = logs(base / rel)
        first = min(asks)
        initial = replies[first]["sha"]
        ensure(
            not asks[first]["past"]
            and initial != current
            and digest(base / rel / (initial + ".jpg")) == initial,
            "different origin",
        )
        ensure(starts.setdefault(name, initial) == initial, "unequal starting views")
        enriched.append([name, label, rel, initial, current, ORDER + text])
    ensure(
        len(starts) == 12 and BASE["desktop_reflect.py"] == VERSIONS["N"],
        "wrong client",
    )
    record = {
        "read_only": source,
        "sources": sources(),
        "order": list(TAGS),
        "files": {
            n: digest(Path(__file__).with_name(n))
            for n in (
                "desktop_recovery_multiview.py",
                "desktop_recovery_glance.patch",
                "desktop_window.py",
                "VENTANA_RECUPERACION.md",
                "desktop_recovery_diagnostic.py",
            )
        },
        "items": fingerprint(enriched),
    }
    p = base / "revGlance.lock.json"
    if new:
        ensure(not any((base / t).exists() for t in TAGS), "existing data")
        with p.open("x") as f:
            json.dump(record, f, indent=2)
    ensure(json.loads(p.read_text()) == record, "different control")
    return enriched, digest(p)


def schedule(rows, tag):
    block = TAGS.index(tag)
    ordered = list(enumerate(rows))
    random.Random(661907 + block).shuffle(ordered)
    for idx, (i, row) in enumerate(ordered, 1):
        name, label, rel, initial, last, text = row
        which = "ABC"[(i + (1 if (i // 3) % 2 else -1) * block) % 3]
        views = {"A": [last], "B": [initial, last], "C": [last, last]}[which]
        yield idx, name, label, which, rel, views, text


def validate(raw, idx, views, text, first):
    ensure(
        set(raw)
        == {"index", "text_sha", "window", "changes", "reason", "reply", "elapsed_us"}
        and raw["index"] == idx
        and raw["text_sha"] == sha(text.encode())
        and type(raw["elapsed_us"]) is int
        and raw["elapsed_us"] > 0,
        "different request",
    )
    verify_window([raw], views)
    ensure(raw["window"][0][0] == first, "not a new window")
    ensure(
        (raw["reason"] == "length" and raw["reply"] is None)
        or (raw["reason"] == "stop" and isinstance(raw["reply"], str)),
        "incomplete reply",
    )
    return status(raw)


def run(folder, host, peer):
    target = Path(folder)
    tag = target.name
    items, proof = prepare(target.parent)
    ensure(tag in TAGS, "unknown run")
    target.mkdir(mode=0o700)
    log = target / "answers.jsonl"
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        sock, addr = s.accept()
        with sock, log.open("x") as f:
            ensure(addr[0] == peer, "wrong peer")
            wire = Wire(sock)
            stream = wire.events()
            ready = next(stream)
            ensure(
                ready
                == {
                    "event": "ready",
                    "sources": sources(),
                    "tag": tag,
                    "binary": "realtime25",
                },
                "unrecognized peer",
            )
            cursor = 1
            for idx, _, _, _, rel, views, text in schedule(items, tag):
                wire.send(
                    "check",
                    index=idx,
                    text=text,
                    images=[encoded(target.parent / rel, v) for v in views],
                )
                result = next(stream)
                ensure(result.pop("event") == "result", "no answer")
                validate(result, idx, views, text, cursor)
                cursor += len(views)
                print(json.dumps(result), file=f, flush=True)
            wire.send("end")
            ensure(next(stream) == {"event": "bye"}, "no closure")
    with (target / "closed.json").open("x") as f:
        json.dump(
            {
                "hash": digest(log),
                "proof": proof,
                "tag": tag,
                "sources": ready["sources"],
            },
            f,
        )


def block(base, tag, rows, proof):
    path = base / tag
    log = path / "answers.jsonl"
    receipt = json.loads((path / "closed.json").read_text())
    ensure(
        receipt
        == {"hash": digest(log), "proof": proof, "tag": tag, "sources": sources()},
        "wrong archive",
    )
    ensure(
        json.loads(path.with_suffix(".client.json").read_text())
        == {
            "tag": tag,
            "protocol": proof,
            "source": sources()[PEER],
            "binary": "realtime25",
        },
        "no end receipt",
    )
    cursor = 1
    data = list(map(json.loads, log.read_text().splitlines()))
    for item, raw in zip(schedule(rows, tag), data, strict=True):
        idx, name, label, variant, _, views, text = item
        value = validate(raw, idx, views, text, cursor)
        cursor += len(views)
        yield variant, name, label, value


def totals(base):
    rows, proof = prepare(base)
    tables = {v: {} for v in "ABC"}
    for tag in TAGS:
        for v, n, k, answer in block(base, tag, rows, proof):
            entry = tables[v].setdefault(n, {})
            ensure(k not in entry, "duplicate result")
            entry[k] = answer
    return {v: summary(t) for v, t in tables.items()}, tables


if __name__ == "__main__":
    op, path, *args = sys.argv[1:]
    b = Path(path)
    if op == "register":
        print(prepare(b, True)[1])
    elif op == "run":
        run(b, *args)
    elif op == "check":
        print(json.dumps(totals(b)[0]))
    else:
        sys.exit("register | run | check")
