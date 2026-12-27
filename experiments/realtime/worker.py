"""Mac: preview preparation on a bounded latest-only queue; one live decision."""

import base64
import contextlib
import hashlib
import http.client
import json
import queue
import re
import socket
import sys
import threading

from bench import OUT, PROMPT, ask, body, clock, power, server
from compare_windows import instruction
from direct import generate
from direct import request as pack
from incremental import incremental
from next_token import QUESTION


def preview(port, data):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        c.request("POST", "/v1/vision/prefetch", data, {"Content-Type": "image/jpeg"})
        r = c.getresponse()
        if r.status != 200:
            raise RuntimeError((r.status, r.read()[:100]))
        return json.loads(r.read())
    finally:
        c.close()


def connect(host, wireport, port, tag, mode, ac, wording="base"):
    runner = int(
        re.findall(
            r'mlx runner is ready" port=(\d+)', (OUT / (tag + ".log")).read_text()
        )[-1]
    )
    fresh = mode.endswith("_fresh")
    split = mode.startswith("split")
    single = split or mode in ("next", "normal", "next_ahead")
    with socket.create_connection((host, int(wireport)), timeout=15) as wire:
        wire.settimeout(60)
        wire.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        lock = threading.Lock()
        closing = threading.Event()
        jobs = {}
        recent = {}
        latest = threading.Condition()
        current = None
        pending = queue.Queue(maxsize=1)

        def send(kind, **row):
            with lock:
                if closing.is_set():
                    return
                wire.sendall(json.dumps(dict(kind=kind, **row)).encode() + b"\n")

        def prepare():
            while True:
                pair = pending.get()
                if pair is None:
                    return
                i, data = pair
                try:
                    send("prepared", idx=i, **preview(runner, data))
                except (
                    OSError,
                    ValueError,
                    RuntimeError,
                    EOFError,
                    http.client.HTTPException,
                ) as exc:
                    send("error", idx=i, error=str(exc))
                    return

        def cancel(key):
            job = jobs.get(key)
            if job:
                stop, c, _ = job
                stop.set()
                with latest:
                    latest.notify_all()
                sock = c.sock
                if sock:
                    with contextlib.suppress(OSError):
                        sock.shutdown(socket.SHUT_RDWR)
            send("cancel_ack", id=key, found=bool(job))

        def evaluate(c, payload):
            c.request(
                "POST",
                "/v1/vision/next",
                json.dumps(payload).encode(),
                {"Content-Type": "application/json"},
            )
            resp = c.getresponse()
            if resp.status != 200:
                raise ValueError(resp.read()[:200])
            return json.loads(resp.read())

        def infer(q, frames, stop, c):
            key = q["id"]
            t = clock()
            try:
                if single:
                    question = (
                        QUESTION
                        if q["epoch"] % 2 == 0
                        else "These four frames are in chronological order. Which way does the ball move? Answer only left or right."
                    )
                    count = len(frames) + int(split)
                    if wording == "recent":
                        question = (
                            instruction("recent", count)
                            if q["epoch"] % 2 == 0
                            else "These four frames are in chronological order. Which way does the ball move between the last two frames? Answer only left or right."
                        )
                    if count == 2:
                        question = question.replace("four frames", "two frames")
                    if count not in (2, 4):
                        raise ValueError("expected two or four observations")
                    payload = pack(frames, question)
                    if stop.is_set():
                        raise InterruptedError()
                    if split:
                        prefix = evaluate(c, incremental(frames, question, True))
                        if "token" in prefix or "text" in prefix:
                            raise RuntimeError("premature output")
                        before = clock()
                        with latest:
                            floor = current[0] if fresh else q["indices"][-1]
                            latest.wait_for(
                                lambda: stop.is_set() or current[0] > floor,
                                timeout=25,
                            )
                            idx, tail = current
                        if stop.is_set():
                            raise InterruptedError()
                        if idx <= floor:
                            raise TimeoutError("no new frame")
                        send(
                            "bind",
                            id=key,
                            idx=idx,
                            sha=hashlib.sha256(base64.b64decode(tail)).hexdigest(),
                            prefix=prefix,
                            floor=floor,
                            wait=clock() - before,
                        )
                        sample = evaluate(c, incremental(frames + [tail], question))
                    elif mode == "normal":
                        text = ""
                        for e in generate(c, payload):
                            text += e["Content"]
                        sample = {
                            "text": text,
                            "tokens": e["PromptEvalCount"],
                            "cached": e["PromptEvalCachedCount"],
                            "eval_us": e["PromptEvalDuration"] / 1000,
                            "decode_us": e["EvalDuration"] / 1000,
                        }
                    else:
                        del payload["Options"]
                        sample = evaluate(c, payload)
                    send("done", id=key, elapsed=clock() - t, **sample)
                    return
                prompt = (
                    PROMPT
                    if q["epoch"] % 2 == 0
                    else "Imágenes en orden cronológico. ¿Cuál es el sentido del movimiento de la pelota? Solo IZQUIERDA o DERECHA."
                )
                request = body(frames, prompt)
                if stop.is_set():
                    raise InterruptedError()
                c.request(
                    "POST",
                    "/api/chat",
                    json.dumps(request).encode(),
                    {"Content-Type": "application/json"},
                )
                text = ""
                for line in c.getresponse():
                    if stop.is_set():
                        break
                    e = json.loads(line)
                    if "error" in e:
                        raise RuntimeError(e["error"])
                    part = e.get("message", {}).get("content", "")
                    if part and not text:
                        send("first", id=key)
                    text += part
                    if e.get("done"):
                        send(
                            "done",
                            id=key,
                            text=text,
                            elapsed=clock() - t,
                            **{
                                k: v
                                for k, v in e.items()
                                if k.endswith(("_count", "_duration", "_reason"))
                            },
                        )
                        return
                if not stop.is_set():
                    raise EOFError("no final chunk")
                send("closed", id=key)
            except (
                OSError,
                ValueError,
                RuntimeError,
                EOFError,
                http.client.HTTPException,
            ) as exc:
                if not stop.is_set():
                    send("error", id=key, error=str(exc))
                    return
                send("closed", id=key)
            finally:
                c.close()
                jobs.pop(key, None)

        thread = threading.Thread(target=prepare, daemon=True)
        thread.start()
        last = clock()
        send(
            "ready",
            mode=mode,
            wording=wording,
            final_width=int(mode[5:].split("_")[0]) if split else None,
        )
        try:
            with wire.makefile("rb") as reader:
                for line in reader:
                    q = json.loads(line)
                    if clock() - last > 30:
                        status = power()
                        if (ac and "AC Power" not in status) or (
                            "Battery Power" in status
                            and int(re.search(r"(\d+)%", status)[1]) < 55
                        ):
                            send("power_stop")
                            return
                        last = clock()
                    if "frame" in q:
                        i = q["frame"]
                        data = base64.b64decode(q["jpeg"], validate=True)
                        recent[i] = q["jpeg"]
                        if split:
                            with latest:
                                current = (i, q.get("small", q["jpeg"]))
                                latest.notify_all()
                        if len(recent) > 32:
                            del recent[next(iter(recent))]
                        send("frame", idx=i, sha=hashlib.sha256(data).hexdigest())
                        if mode in ("ahead", "next_ahead"):
                            if pending.full():
                                with contextlib.suppress(queue.Empty):
                                    old, _ = pending.get_nowait()
                                    send("skipped", idx=old)
                            pending.put_nowait((i, data))
                    elif "cancel" in q:
                        cancel(q["cancel"])
                    elif "finish" in q:
                        pending.put(None, timeout=10)
                        thread.join(15)
                        for _, _, task in list(jobs.values()):
                            task.join(10)
                        if jobs or thread.is_alive():
                            raise TimeoutError("unfinished work")
                        send("finished")
                        return
                    else:
                        if len(jobs) >= 3:
                            raise RuntimeError("generation bound exceeded")
                        frames = [recent[i] for i in q["indices"]]
                        stop = threading.Event()
                        c = http.client.HTTPConnection(
                            "127.0.0.1", runner if single else port, timeout=60
                        )
                        task = threading.Thread(
                            target=infer, args=(q, frames, stop, c), daemon=True
                        )
                        jobs[q["id"]] = (stop, c, task)
                        task.start()
        finally:
            closing.set()
            if thread.is_alive():
                with contextlib.suppress(queue.Full):
                    pending.put(None, timeout=1)
            remaining = list(jobs.values())
            for stop, c, _ in remaining:
                stop.set()
                if c.sock:
                    with contextlib.suppress(OSError):
                        c.sock.shutdown(socket.SHUT_RDWR)
            for _, _, task in remaining:
                task.join(3)
            thread.join(3)


def main(host, wireport, binary, tag, mode, condition, wording="base"):
    assert wording in ("base", "recent")
    ac = condition == "ac"
    status = power()
    print(status, flush=True)
    if ac and "AC Power" not in status:
        raise RuntimeError("AC required")
    assert mode in (
        "off",
        "cache",
        "ahead",
        "normal",
        "next",
        "next_ahead",
        "split96",
        "split160",
        "split64",
        "split96_fresh",
        "split160_fresh",
        "split64_fresh",
        "split48_fresh",
    )
    with server(binary, tag, 0 if mode == "off" else 32 << 20) as port:
        frames = json.loads((OUT / "frames.json").read_text())
        print("warm", ask(port, frames[32:36]), flush=True)
        connect(host, wireport, port, tag, mode, ac, wording)
    print(power())


if __name__ == "__main__":
    main(*sys.argv[1:])
