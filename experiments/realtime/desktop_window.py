"""Bounded visual handoff into MLX. No fabricated turns or cancellation.

Use local sequential frame numbers on the private session. The public camera
indices stay independent; the baton and the matching SHA receipts tie the two
domains together. One decoder, one concurrent interrupt producer.
"""

import base64
import hashlib
import json

from desktop_reactive import LIMIT, turn_payload
from desktop_session import VisualSession
from desktop_stream import read_steps


def verify_transfer(key, event, queries, frames, executed, revoked):
    """An ordered import has local observation numbers, not revision parents."""
    _, q = queries[key]
    rows = event["steps"]
    last = rows[-1]
    if (
        event.get("route")
        or q.get("parent")
        or last.get("adapter") != "mlx"
        or any(name in last for name in ("view_groups", "memory", "earlier"))
    ):
        raise ValueError("mixed observation routes")
    same = [k for k in executed if queries[k][1]["seq"] == q["seq"]]
    if q.get("receipt") != (same[-1] if same else 0):
        raise ValueError("invalid prior action")
    trail = last.get("baton")
    if (
        not isinstance(trail, list)
        or len(trail) > 2
        or any(
            r.get("adapter") != "mlx"
            or r.get("baton") != trail
            or r.get("receipt") != q["receipt"]
            for r in rows
        )
    ):
        raise ValueError("inconsistent observation provenance")
    ids = [item[0] for item in trail]
    if ids and (
        ids != same[-2:] and not (len(same) > 2 and ids == [same[0], same[-1]])
    ):
        raise ValueError("history not from confirmed actions")
    for ticket, idx, sha in trail:
        prior = queries[ticket][1]
        if not (
            ticket < key
            and ticket not in revoked
            and prior["idx"] == idx < q["idx"]
            and frames[idx][0] == sha
            and all(prior.get(f) == q.get(f) for f in ("goal", "seq", "size", "focus"))
        ):
            raise ValueError("invalid public image receipt")
    verify_window(rows, [row[-1] for row in trail] + [frames[q["idx"]][0]])


def verify_window(rows, camera):
    """Cross-check the receipt log, independently of the importer."""
    if not rows:
        raise ValueError("empty window")
    last = rows[-1]
    images = last["window"]
    if not 1 <= len(images) <= 3 or [s for _, s in images] != camera:
        raise ValueError("receipt pixels differ")
    start = images[0][0]
    if (
        type(start) is not int
        or start < 1
        or [i for i, _ in images] != list(range(start, start + len(images)))
    ):
        raise ValueError("nonconsecutive window")
    if (
        last.get("changes", []) != [i for i, _ in images[:-1]]
        or last.get("memory")
        or last.get("earlier")
    ):
        raise ValueError("wrong earlier observations")


class Window:
    def __init__(self, link):
        if not link.can_window:
            raise RuntimeError("unnegotiated connection")
        self.link = link

    @classmethod
    def connect(cls, port):
        return cls(VisualSession(port, endpoint="converse", timeout=120, window=True))

    def close(self):
        self.link.close()

    def interrupt(self):
        self.link.interrupt()

    def reset_epoch(self):
        link = self.link
        if link.active:
            raise ValueError("decoder in use")
        link.send("forget")
        receipt = link.receive()
        if (
            receipt.get("event") != "forgotten"
            or receipt.get("id", 0) != link.job_cursor
            or receipt.get("frame", 0) != link.frame_cursor
            or link.nacks
        ):
            raise ValueError("incomplete window fence")

    def run(self, q, jpeg, live, progress, *, prior_views=()):
        cancel = {"reason": "cancelled", "text": None}
        link = self.link
        if not isinstance(prior_views, tuple) or len(prior_views) > 2:
            raise ValueError("window size")
        if not live():
            return cancel
        payload = turn_payload(q, "low")
        payload["changes"] = len(prior_views)
        self.reset_epoch()
        receipt = []
        for img in (*prior_views, jpeg):
            if not live():
                return cancel
            if not isinstance(img, str) or not 0 < len(img) <= 2**21:
                raise ValueError("invalid observation")
            raw = base64.b64decode(img, validate=True)
            if len(raw) > 1 << 20:
                raise ValueError("oversized observation")
            sha = hashlib.sha256(raw).hexdigest()
            frame = link.frame_cursor + 1
            link.send("observe", frame=frame, payload={"sha256": sha, "jpeg": img})
            ev = link.receive()
            if (ev.get("event"), ev.get("frame"), ev.get("sha256")) != (
                "observed",
                frame,
                sha,
            ):
                raise ValueError("wrong observation receipt")
            receipt.append([frame, sha])
        with link.lock:
            if not live():
                return cancel
            link.active = ticket = link.job_cursor + 1
            link.send("next", id=ticket, frame=frame, payload=payload)
        try:
            accepted = False
            rows = []
            while True:
                ev = link.receive()
                op = ev.get("event")
                if ev.get("id") != ticket or ev.get("frame") != frame:
                    raise ValueError("foreign transaction")
                if op == "accepted" and not accepted:
                    accepted = True
                    continue
                if not accepted:
                    raise ValueError("missing admission")
                if op == "discard" and not live():
                    return cancel
                if op not in ("step", "result") or len(rows) >= LIMIT:
                    raise ValueError("invalid visual event")
                row = ev["body"]
                if row["step"] != len(rows) or bool(row["finish"]) != (op == "result"):
                    raise ValueError("invalid chunk order")
                rows.append(row)
                if op == "step":
                    if live():
                        progress(row)
                    continue
                if not live():
                    return cancel
                final = dict(row, window=receipt)
                verify_window([final], [sha for _, sha in receipt])
                answer = read_steps(
                    (json.dumps(item) for item in rows),
                    live,
                    lambda _: None,
                    LIMIT,
                    True,
                )
                progress(final)
                return answer if live() else cancel
        finally:
            with link.lock:
                link.active = 0
