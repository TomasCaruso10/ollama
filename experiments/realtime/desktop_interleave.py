"""Send only instruction edits to a live, disposable desktop.

The timing comes from public turn boundaries in the local experiment log.
Nothing in this driver sends keys, coordinates or a successful plan.
"""

import contextlib
import json
import subprocess
import sys
import time
from pathlib import Path

from desktop_audit import verify

ORIGINAL = (
    "Reemplazá todo el contenido por Informe anual de mantenimiento y guardá la nota."
)
NEW = "Reemplazá todo por Febrero y guardá el archivo."


def signal(trigger, event, p):
    if trigger == "prefill":
        return event == "ask"
    if trigger == "token":
        return event == "first"
    if trigger == "typing":
        return event == "execute" and p["op"] == "TYPE"
    raise ValueError("invalid boundary")


def run(path, host, peer, trigger, source_mode="direct"):
    signal(trigger, "", {})
    if source_mode not in ("direct", "messages"):
        raise ValueError("unknown source")
    path = Path(path)
    cmd = [
        sys.executable,
        "-u",
        str(Path(__file__).with_name("desktop_run.py")),
        str(path),
        host,
        peer,
        "800",
        "14",
        "live",
        "text",
    ]
    with contextlib.ExitStack() as stack:
        sender = None
        incoming = []
        if source_mode == "messages":
            sender = stack.enter_context(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-u",
                        str(Path(__file__).with_name("desktop_textstream.py")),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    encoding="utf8",
                    bufsize=1,
                )
            )
        child = stack.enter_context(
            subprocess.Popen(
                cmd,
                stdin=sender.stdout if sender else subprocess.PIPE,
                encoding="utf8",
                bufsize=1,
            )
        )
        if sender:
            sender.stdout.close()
        partials = 0

        def send(kind, text=""):
            nonlocal partials
            if not sender:
                child.stdin.write(json.dumps({"kind": kind, "text": text}) + "\n")
                child.stdin.flush()
                return

            def emit(op, num=0, n=0, delta=None):
                data = {"event": op}
                if op != "stop":
                    data.update(utterance=num, revision=n)
                if delta is not None:
                    data.update(text=delta)
                incoming.append([time.monotonic(), data])
                sender.stdin.write(json.dumps(data) + "\n")
                sender.stdin.flush()

            if kind == "draft":
                if not partials:
                    emit("start", 2)
                    emit("final", 1, 2, ORIGINAL)
                partials += 1
                emit("partial", 2, partials, text)
            elif kind == "stop":
                emit("stop")
            elif partials:
                emit("partial", 2, 1, "mensaje fuera de orden")
                emit("final", 2, partials + 1, text)
                emit("final", 1, 3, ORIGINAL)
                emit("final", 2, partials + 1, text)
            else:
                emit("start", 1)
                emit("final", 1, 1, text)

        limit = time.monotonic() + 230
        file = path / "live" / "events.jsonl"
        try:
            while (
                not file.is_file() and child.poll() is None and time.monotonic() < limit
            ):
                time.sleep(0.02)
            if not file.exists():
                raise TimeoutError("no desktop")
            with file.open() as src:
                issued = changed = stopped = False
                while child.poll() is None and time.monotonic() < limit:
                    start = src.tell()
                    line = src.readline()
                    if not line.endswith("\n"):
                        src.seek(start)
                        time.sleep(0.005)
                        continue
                    _, ev, p = json.loads(line)
                    if not issued and ev == "frame":
                        send("commit", ORIGINAL)
                        issued = True
                    elif issued and not changed and signal(trigger, ev, p):
                        if trigger == "prefill":
                            time.sleep(0.14)
                        if trigger == "typing":
                            time.sleep(0.105)
                        send("draft", "Reem")
                        time.sleep(0.12)
                        send("draft", "Reemplazá todo")
                        time.sleep(0.30)
                        send("commit", NEW)
                        changed = True
                    elif (
                        ev == "idle" and not stopped and (not changed or p["seq"] >= 4)
                    ):
                        time.sleep(0.50)
                        send("stop")
                        stopped = True
                if child.poll() is None:
                    raise TimeoutError(trigger)
        finally:
            if child.poll() is None:
                with contextlib.suppress(OSError):
                    send("stop")
                try:
                    child.wait(12)
                except subprocess.TimeoutExpired:
                    child.terminate()
        if sender:
            (path / "sent.json").write_text(json.dumps(incoming))
            sender.stdin.close()
            if sender.wait(5) != 0:
                raise RuntimeError("incomplete text channel")
        if child.returncode != 0:
            raise RuntimeError("incomplete live trial")
    (path / "trigger.txt").write_text(trigger)
    print(analyze(path))


def analyze(root):
    path = Path(root) / "live"
    summary = verify(path)
    rows = [json.loads(l) for l in (path / "events.jsonl").read_text().splitlines()]

    def first(event, test):
        return next((t for t, k, p in rows if k == event and test(p)), None)

    if (path.parent / "sent.json").exists():
        from desktop_textstream import TextStream

        sent = json.loads((path.parent / "sent.json").read_text())
        received = [(p["kind"], p["text"]) for _, k, p in rows if k == "input"]
        state = TextStream()
        verified = [
            entry for _, data in sent if (entry := state.offer(data)) is not None
        ]
        if verified != received or sum(k == "commit" for k, _ in received) != 2:
            raise ValueError("unconfirmed revision or partial")
    original = first("input", lambda p: p["kind"] == "commit")
    draft = next(
        (
            p["received"]
            for t, k, p in rows
            if k == "input"
            and p["kind"] == "draft"
            and original is not None
            and t > original
        ),
        None,
    )
    replaced = next(
        (p["received"] for _, k, p in rows if k == "input" and p["text"] == NEW), None
    )
    if draft is None:
        return {"exercised": False, "actions": summary["executed"]}
    if replaced is None:
        raise ValueError("no replacement")
    before = {p["id"] for t, k, p in rows if k == "ask" and t < draft}
    physical = first("interrupted", lambda p: p["id"] in before)
    discarded = first("discard", lambda p: p["id"] in before)
    acknowledged = first("cancel_ack", lambda p: p["id"] in before)
    revoked = first("revision", lambda p: p["id"] in before)
    replacement_ask = next(
        (t for t, k, p in rows if k == "ask" and t >= replaced and p["goal"] == NEW),
        None,
    )
    stop = physical or discarded
    if stop is not None and stop < draft:
        raise ValueError("stop before revision")
    first_press = next(
        (
            p["first_press"]
            for _, k, p in rows
            if k == "executed"
            and p.get("first_press") is not None
            and p["first_press"] >= replaced
        ),
        None,
    )
    for t, k, p in rows:
        if k == "execute" and p["id"] in before and t > draft:
            raise ValueError("obsolete action")
        if k in ("execute", "ask") and draft < t < replaced:
            raise ValueError("draft authorized execution")
    new_action = next(
        (
            t
            for t, k, p in rows
            if k == "execute" and t >= replaced and p["op"] not in ("DONE", "WAIT")
        ),
        None,
    )
    target = path / "home/work/note.txt"
    saved = (
        not target.is_symlink()
        and target.is_file()
        and target.stat().st_size <= 128
        and target.read_text() in ("Febrero", "Febrero\n")
    )
    typed = first("execute", lambda p: p["op"] == "TYPE")

    def ms(at, since=draft):
        return None if at is None else round(1000 * (at - since), 2)

    return {
        "exercised": stop is not None,
        "saved": saved,
        "new_physical_ms": None
        if first_press is None
        else round(1000 * (first_press - replaced), 2),
        "cancelled": summary["cancelled"],
        "interrupted": summary["interrupted"],
        "characters_before_stop": sum(
            p.get("characters_sent", 0) for _, k, p in rows if k == "interrupted"
        ),
        # Legacy "stop" includes worker retirement and is not a local brake.
        "to_stop_ms": ms(stop),
        "to_revision_ms": ms(revoked),
        "to_ack_ms": ms(acknowledged),
        "to_discard_ms": ms(discarded),
        "to_key_stop_ms": ms(physical),
        "commit_to_new_query_ms": ms(replacement_ask, replaced),
        "to_new_input_ms": None
        if new_action is None
        else round(1000 * (new_action - replaced), 2),
        "while_typing": sum(
            1
            for t, k, _ in rows
            if k == "frame" and physical and typed and typed < t < physical
        ),
        "frames": summary["frames"],
        "gap": summary["max_gap"],
        "actions": summary["executed"],
    }


if __name__ == "__main__":
    if len(sys.argv) == 2:
        print(analyze(sys.argv[1]))
    else:
        run(*sys.argv[1:])
