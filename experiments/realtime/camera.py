"""Ubuntu: synthetic frames over an existing private link. No desktop access."""

import argparse
import base64
import hashlib
import io
import json
import math
import queue
import socket
import threading
import time

from PIL import Image, ImageDraw
from trajectory import Motion

clock = time.monotonic


def position(i, hz, motion=None):
    if motion and motion.positions:
        return motion.x(i)
    block, phase = divmod(i, 3 * hz)
    u = min(11.0, phase * 4 / hz)
    return round(14 + 12 * (11 - u if block % 2 else u))


def frame(i, hz, width, motion=None):
    x = position(i, hz, motion)
    y = round(55 + 28 * math.sin(i * 4 / (hz * 66)))
    im = Image.new("RGB", (160, 120), (69, 76, 86))
    green = 190 if motion and motion.positions else 180 + (i // (hz * 3)) % 75
    ImageDraw.Draw(im).ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, green, 20))
    if width != 160:
        im = im.resize((width, width * 3 // 4), Image.Resampling.LANCZOS)
    f = io.BytesIO()
    im.save(f, format="JPEG", quality=93)
    return f.getvalue()


def run(c, f, hz, seconds, width, count, step, change, seed=0, lookback=0):
    motion = Motion(hz, hz * seconds, seed)
    rx = queue.Queue()

    def receive():
        try:
            with c.makefile("rb") as reader:
                for line in reader:
                    rx.put((clock(), json.loads(line)))
        finally:
            rx.put((clock(), {"kind": "eof"}))

    # Never block the capture clock in sendall. Bound the backlog; fail
    # explicitly on sustained overload instead of inventing missed frames.
    outbound = queue.Queue(maxsize=30 * hz)

    def transmit():
        try:
            while True:
                packet = outbound.get()
                c.sendall(json.dumps(packet).encode() + b"\n")
                if "finish" in packet:
                    return
        except OSError as exc:
            rx.put((clock(), {"kind": "error", "reason": str(exc)}))

    def send(**data):
        outbound.put_nowait(data)

    threading.Thread(target=receive, daemon=True).start()
    _, ready = rx.get(timeout=120)
    assert ready["kind"] == "ready", ready
    sender = threading.Thread(target=transmit, daemon=True)
    sender.start()
    start = clock()

    def log(*row):
        print(
            json.dumps([clock() - start, *row], separators=(",", ":")),
            file=f,
            flush=True,
        )

    split = ready["mode"].startswith("split")
    if split:
        assert count in (2, 4)
    if lookback:
        assert split and ready["mode"].endswith("_fresh") and lookback > 0
        ready = {**ready, "lookback": lookback}
    if seed:
        ready = {**ready, "scene_seed": seed}
    log("start", hz, seconds, width, count, step, change, ready)
    n = seq = epoch = 0
    selected = -1
    active = None

    def invalidate():
        nonlocal active
        if active is not None:
            log("cancel", active)
            send(cancel=active)
            active = None

    while True:
        now = clock() - start
        if now >= seconds:
            break
        if now >= n / hz:
            jpeg = frame(n, hz, width, motion)
            log("frame", n, hashlib.sha256(jpeg).hexdigest())
            if outbound.qsize() > 1:
                log("backlog", n, outbound.qsize())
            payload = {"frame": n, "jpeg": base64.b64encode(jpeg).decode()}
            if split and ready["final_width"] != width:
                payload["small"] = base64.b64encode(
                    frame(n, hz, ready["final_width"], motion)
                ).decode()
            send(**payload)
            if n and change and n % change == 0:
                epoch += 1
                log("change", epoch)
                invalidate()
            n += 1
        if active is None and n > (count - 1) * step + lookback and n - 1 > selected:
            selected = n - 1
            indices = [
                selected - lookback - i * step
                for i in reversed(range(count - 1 if split else count))
            ]
            seq += 1
            active = seq
            log("submit", seq, indices, epoch)
            send(id=seq, indices=indices, epoch=epoch)
        try:
            at, event = rx.get(timeout=max(0, min(n / hz, seconds) - clock() + start))
        except queue.Empty:
            continue
        log("rx", at - start, event)
        kind = event["kind"]
        if kind in ("error", "eof", "power_stop"):
            raise RuntimeError(event)
        if kind == "done" and active == event["id"]:
            log("publish", active, epoch, n - 1)
            active = None
    invalidate()
    send(finish=True)
    deadline = clock() + 60
    while clock() < deadline:
        at, event = rx.get(timeout=deadline - clock())
        log("rx", at - start, event)
        if event["kind"] == "finished":
            break
        if event["kind"] in ("error", "eof", "power_stop"):
            raise RuntimeError(event)
    else:
        raise TimeoutError("drain")
    sender.join(1)
    assert not sender.is_alive()
    log("end", n, seq)
    if n != hz * seconds:
        raise ValueError("frame deadline")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output")
    p.add_argument("bind")
    p.add_argument("peer")
    for key, value in {
        "hz": 10,
        "seconds": 30,
        "width": 160,
        "count": 4,
        "step": 1,
        "change": 207,
        "seed": 0,
        "lookback": 0,
    }.items():
        p.add_argument("--" + key, type=int, default=value)
    a = p.parse_args()
    assert (
        a.hz > 0
        and a.seconds > 0
        and a.count >= 2
        and a.step >= 1
        and a.lookback >= 0
        and (a.count - 1) * a.step + a.lookback < 32
    )
    with socket.socket() as listener, open(a.output, "x") as f:
        listener.settimeout(120)
        listener.bind((a.bind, 0))
        listener.listen(1)
        print(listener.getsockname()[1], flush=True)
        c, peer = listener.accept()
        with c:
            if peer[0] != a.peer:
                raise ValueError("unexpected peer")
            c.settimeout(150)
            c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            run(
                c,
                f,
                a.hz,
                a.seconds,
                a.width,
                a.count,
                a.step,
                a.change,
                a.seed,
                a.lookback,
            )


if __name__ == "__main__":
    main()
