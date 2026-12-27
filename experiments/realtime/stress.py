"""Loopback protocol test only. No MLX and no directions scored.

Replays measured service intervals and intentionally delivers cancelled
requests out of order. The observer must never publish a cancelled ID.
"""

import base64
import hashlib
import json
import socket
import sys
from time import monotonic as clock

# Load the verifier and renderer together, before a long session starts.
from audit import audit
from camera import run


def intervals(path):
    values = []
    with open(path) as f:
        for line in f:
            row = json.loads(line)
            if row[1] == "rx" and row[3]["kind"] == "done":
                values.append(row[3]["elapsed"])
    assert values and all(0 < t < 10 for t in values)
    return values


def replay(conn, times):
    import heapq

    with conn, conn.makefile("rb") as f:
        conn.settimeout(60)

        def send(**fields):
            conn.sendall(json.dumps(fields).encode() + b"\n")

        events = []
        frames = {}
        send(kind="ready", mode="replay")
        for line in f:
            q = json.loads(line)
            if "frame" in q:
                i = q["frame"]
                frames[i] = base64.b64decode(q["jpeg"], validate=True)
                if len(frames) > 32:
                    del frames[next(iter(frames))]
                send(kind="frame", idx=i, sha=hashlib.sha256(frames[i]).hexdigest())
            elif "cancel" in q:
                send(kind="cancel_ack", id=q["cancel"], found=True)
            elif "id" in q:
                assert all(i in frames for i in q["indices"])
                seq = q["id"]
                delay = times[(seq - 1) % len(times)]
                heapq.heappush(events, (clock() + delay, seq))
            while events and (events[0][0] <= clock() or "finish" in q):
                _, seq = heapq.heappop(events)
                send(
                    kind="done",
                    id=seq,
                    text="null",
                    prompt_eval_duration=0,
                    eval_duration=0,
                )
            if "finish" in q:
                send(kind="finished")
                return
        raise EOFError("premature close")


def test(path, source, seconds, change):
    from concurrent.futures import ThreadPoolExecutor

    with socket.socket() as listener, open(path, "x") as out:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                replay,
                socket.create_connection(listener.getsockname()),
                intervals(source),
            )
            c, _ = listener.accept()
            with c:
                c.settimeout(30)
                c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                run(c, out, 10, seconds, 160, 4, 1, change)
            fut.result()
    result = audit(path)
    assert result["late"] == result["cancelled"] > 0
    print(
        {
            k: result[k]
            for k in ("frames", "jobs", "cancelled", "late", "published", "ack")
        }
    )


if __name__ == "__main__":
    test(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
