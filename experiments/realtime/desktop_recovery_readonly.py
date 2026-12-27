"""Retrospective classifier probe. No display, keyboard or event executor."""

import json
import random
import socket
import statistics
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint as filehash
from desktop_recovery_check import audit, expected
from desktop_recovery_family_check import audit as other
from desktop_recovery_interference import review
from desktop_recovery_transfer import MODE, READY
from desktop_reuse import fingerprint, request, sha, terminal
from desktop_wire import FrameCodec, Wire

VERSIONS = {
    "N": "6462385de6e73dfeb3cc6f7822b51d37f6eacad63146c5f89db7b34860955713",
    "O": "c670ae25c1784ae1f7ff504393b6531a008d7c306e49f0446d30112baf57d606",
}
LABELS = ("CHANGE", "SAVE", "DONE", "UNKNOWN")


def logs(path):
    events = list(map(json.loads, (path / "events.jsonl").read_text().splitlines()))
    return (
        {p["id"]: p for _, k, p in events if k == "ask"},
        {p["id"]: p for _, k, p in events if k == "result"},
        [p["id"] for _, k, p in events if k == "executed"],
    )


def prompt(q):
    return json.dumps(
        {"request": q["goal"], "delivered": q["past"]},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def inputs(base):
    result = []
    for n in range(1, 6):
        folder = base / f"revHold{n}"
        series = audit(folder)
        alt = f"revZeroF{n}"
        _, observed = review(base, alt)
        for side in ("left", "right"):
            case, value = expected(series["series"], side)
            item = observed[case]
            ensure(item["seen"] and series["items"][side]["all"], "bad pair")
            name = "brief" + side
            src = folder / name
            asks, replies, delivered = logs(src)
            first = next(
                key
                for key, q in asks.items()
                if q["past"] and q["past"][-1] == "TYPE " + value
            )
            last = delivered[-1]
            ensure(
                replies[last]["text"] == "DONE"
                and any(
                    first <= k < last and replies[k]["text"].upper() == "KEY CTRL+S"
                    for k in delivered
                ),
                "missing save",
            )
            before = prompt(asks[first])
            for target, root, digest, text in (
                ("SAVE", folder.name, replies[first]["sha"], before),
                ("CHANGE", alt, item["first"]["sha"], before),
                ("DONE", folder.name, replies[last]["sha"], prompt(asks[last])),
            ):
                result.append((case, target, root + "/" + name, digest, text))
    for n, scene, job, label in (
        (1, "Formula", "job02", "SAVE"),
        (2, "Traslado", "job04", "DONE"),
    ):
        folder = base / f"revFresh{n}"
        ensure(not other(folder)[job]["all"], "not a missed correction")
        asks, replies, _ = logs(folder / job)
        k = next(k for k, q in asks.items() if (q.get("review") or [""])[0] == "verify")
        result.append(
            (scene, label, folder.name + "/" + job, replies[k]["sha"], prompt(asks[k]))
        )
    ensure(
        len(result) == 32 and len({(x[0], x[1]) for x in result}) == 32,
        "not all states",
    )
    for _, _, name, digest, _ in result:
        ensure(filehash(base / name / (digest + ".jpg")) == digest, "changed JPEG")
    return result


def locked(base, new=False):
    rows = inputs(base)
    data = {
        "profiles": VERSIONS,
        "digest": fingerprint(rows),
        "cases": [[r[0], r[1], r[3], sha(r[4].encode())] for r in rows],
        "files": {
            s: filehash(Path(__file__).with_name(s))
            for s in (
                "VERIFICADOR_RECUPERACION.md",
                "desktop_recovery_readonly.py",
                "desktop_recovery_audit.patch",
                "desktop_recovery_audit_direct.patch",
            )
        },
    }
    p = base / "readOnly.lock.json"
    if new:
        ensure(
            not any((base / ("readOnly" + letter)).exists() for letter in VERSIONS),
            "known set",
        )
        with p.open("x") as f:
            json.dump(data, f, indent=2)
    ensure(json.loads(p.read_text()) == data, "changed read-only experiment")
    return rows, filehash(p)


def schedule(rows, profile):
    ensure(profile in VERSIONS, "variant")
    samples = list(rows)
    random.Random(197721).shuffle(samples)
    return samples if profile == "N" else samples[::-1]


def query(index, row):
    return request(index, row[-1], None) | {"focus": "pointer"}


def run(folder, host, peer, profile, mode):
    root = Path(folder)
    rows, seal = locked(root.parent)
    ensure(
        mode == MODE and root.name == "readOnly" + profile and profile in VERSIONS,
        "unexpected probe",
    )
    root.mkdir(mode=0o700)
    with socket.socket() as sock:
        sock.bind((host, 0))
        sock.listen(1)
        sock.settimeout(120)
        print(sock.getsockname()[1], flush=True)
        c, a = sock.accept()
        with c, (root / "answers.jsonl").open("x") as out:
            ensure(a[0] == peer, "unexpected host")
            wire = Wire(c)
            stream = wire.events()

            def get(event):
                m = next(stream)
                ensure(m["event"] == event, "expected " + event)
                return m

            ensure(get("ready") == READY, "wrong client")
            for idx, row in enumerate(schedule(rows, profile), 1):
                wire.send("reset")
                ensure(
                    get("reset_ack")["cleared"] == [idx - 1, idx - 1],
                    "previous turn still active",
                )
                view = row[3]
                data = (root.parent / row[2] / (view + ".jpg")).read_bytes()
                ensure(sha(data) == view, "frame changed")
                wire.send("frame", idx=idx, sha=view, **FrameCodec().pack(data))
                seen = get("seen")
                ensure(seen["idx"] == idx and seen["sha"] == view, "different view")
                q = query(idx, row)
                wire.send("ask", **q)
                ans = next(stream)
                while ans["event"] in ("first", "progress"):
                    ensure(ans["id"] == idx, "wrong turn")
                    ans = next(stream)
                ensure(ans["event"] == "result", "missing result")
                item = terminal(ans, idx, view, 0, False)
                wire.send("drain")
                receipt = get("drained")["engine"]
                ensure(
                    receipt["acks"] == 1 and not receipt["during"],
                    "unexpected feedback",
                )
                print(
                    json.dumps(
                        {
                            "lock": seal,
                            "client": profile,
                            "prompt": fingerprint(q),
                            "result": item,
                        }
                    ),
                    file=out,
                    flush=True,
                )
            wire.send("end")
            get("bye")
    with (root / "closed").open("x") as stream:
        stream.write(filehash(root / "answers.jsonl"))


def status(turn):
    if turn["reason"] == "length":
        return "LIMIT"
    ensure(turn["reason"] == "stop", "incomplete")
    word = (turn["reply"] or "").strip()
    return word if word in LABELS else "INVALID"


def check(base, profile):
    root = base / ("readOnly" + profile)
    rows, token = locked(base)
    log = root / "answers.jsonl"
    ensure((root / "closed").read_text() == filehash(log), "no closed record")
    data = json.loads(root.with_suffix(".client.json").read_text())
    ensure(
        data
        == {
            "tag": root.name,
            "source": VERSIONS[profile],
            "protocol": token,
            "binary": READY["binary"],
        },
        "wrong client receipt",
    )
    records = list(map(json.loads, log.read_text().splitlines()))
    ensure(len(records) == len(rows), "missing query")
    results = {}
    for idx, (row, raw) in enumerate(
        zip(schedule(rows, profile), records, strict=True), 1
    ):
        turn = raw["result"]
        ensure(
            raw["prompt"] == fingerprint(query(idx, row))
            and raw["lock"] == token
            and raw["client"] == profile
            and turn["id"] == idx
            and turn["view"] == row[3],
            "different observation",
        )
        results.setdefault(row[0], {})[row[1]] = status(turn)
    return results, statistics.median(
        item["result"]["elapsed_us"] / 1e6 for item in records
    )


if __name__ == "__main__":
    op, path, *args = sys.argv[1:]
    if op == "register":
        print(locked(Path(path), True)[1])
    elif op == "run":
        run(path, *args)
    elif op == "check":
        print(check(Path(path), *args))
    else:
        sys.exit("register | run | check")
