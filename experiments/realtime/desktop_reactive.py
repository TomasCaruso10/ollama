"""Multiplex visible-screen revisions on one MLX session.

The GUI owner allocates the action IDs. Sending a later observation does not
itself invalidate anything. On an explicit visual revision, only the two
IDs and the frame reference cross into the runner. A changed *goal* always
requires a new, complete prompt. The receiver is also a publication fence:
no output from the old ticket is eligible for physical input after a change.
"""

import base64
import hashlib
import http.client
import json
import queue
import threading
import time
from dataclasses import dataclass, field

from continuation import BOUNDARIES
from desktop_session import VisualSession
from desktop_stream import read_steps
from desktop_wire import FrameCodec
from direct import request

now = time.monotonic
LIMIT = 40


def turn_payload(
    q, effort, *, chronological=False, allowance=0, contract="", headroom=0
):
    from desktop_chat import packet
    from desktop_precision import LEVELS

    if effort not in ("low", "minimal", "none") and effort not in LEVELS.values():
        raise ValueError("unsupported local effort")
    if effort in LEVELS.values() and allowance:
        raise ValueError("cannot mix fine effort and token allowance")
    if type(allowance) is not int or (
        allowance != 0 and (not 8 <= allowance <= 464 or effort == "none")
    ):
        raise ValueError("invalid local allowance")
    if (
        type(headroom) is not int
        or not 0 <= headroom <= 384
        or (headroom and (allowance or effort not in ("low", "minimal")))
    ):
        raise ValueError("invalid visual headroom")
    system, user = packet(q, "", effort)["messages"]
    if contract:
        from desktop_contract import guide

        system["content"] = guide(contract)
    if "focus" in q:
        if q["focus"] != "pointer":
            raise ValueError("unknown keyboard routing")
        system["content"] += (
            "\nInput device: keyboard focus follows the pointer. "
            "MOVE x y directs keyboard input to the window under that pixel "
            "without activating any button. CLICK x y also presses and releases "
            "the left button and can change the contents."
        )
    content = user["content"]
    if chronological:
        from desktop_chronology import context

        content = context(q)
    if contract in ("map", "aim", "cursor", "proof"):
        from desktop_reflect import grounded, orient

        if "targets" not in q:
            initial = orient(q, effort)
            if contract == "proof" and q.get("review"):
                initial["text"] += "\nSummarize outcomes briefly, in one line."
            return initial
        if contract == "aim":
            from desktop_reflect import position

            content = position(q)
        else:
            content = grounded(q)
            if contract in ("cursor", "proof") and q["past"]:
                from desktop_reflect import pointer

                content += "\n" + pointer(q["past"], q["size"])
    if contract == "keys":
        from desktop_reflect import concise

        if q.get("partial") or q.get("turns") or chronological:
            raise ValueError("single goal required")
        content = concise(q)
    if contract in ("reflect", "keys", "map", "aim", "cursor", "proof"):
        from desktop_reflect import repetition

        content += repetition(q["past"])
    if "review" in q:
        from desktop_reflect import notice

        if contract not in ("reflect", "keys", "map", "aim", "cursor", "proof"):
            raise ValueError("review requires explicit contract")
        if contract == "proof":
            from desktop_reflect import audit_notice

            content += audit_notice(q["review"])
        else:
            content += notice(q["review"])
    return {
        "kind": "inkling2",
        "system": system["content"],
        "text": content,
        "field": "action",
        "effort": effort,
        "budget": 512,
        **({"headroom": headroom} if headroom else {}),
        **({"allowance": allowance, "measure": True} if allowance else {}),
    }


@dataclass
class Work:
    q: dict
    sha: str
    route: str
    start: float = field(default_factory=now)
    accepted: bool = False
    cancelled: bool = False
    parts: list = field(default_factory=list)
    prior: list | None = None
    changes: tuple = ()
    earlier: tuple = ()
    widths: tuple = ()


class Bridge:
    """All work state belongs to one event loop; two bounded transport readers."""

    def __init__(
        self,
        wire,
        link,
        prompt,
        follower=None,
        *,
        effort=None,
        depth=0,
        resume=False,
        anchor=False,
        chronological=False,
        changes=0,
        allowance=0,
        grouped=False,
        contract="",
        headroom=0,
    ):
        self.wire = wire
        self.link = link
        self.prompt = prompt
        self.follower = follower
        self.effort = effort
        self.allowance = allowance
        if contract and not effort:
            raise ValueError("input contract requires native completion")
        self.contract = contract
        if (
            type(headroom) is not int
            or not 0 <= headroom <= 384
            or (headroom and (allowance or effort not in ("low", "minimal")))
        ):
            raise ValueError("invalid visual headroom")
        self.headroom = headroom
        if (
            type(changes) is not int
            or not 0 <= changes <= 2
            or (changes and ((depth > 1 and not anchor) or not effort))
        ):
            raise ValueError(
                "changes require native turns and explicit anchoring for two prior actions"
            )
        self.changes = changes
        if grouped and not (resume and depth and changes):
            raise ValueError("grouped boundaries require temporal history")
        self.grouped = grouped
        if chronological and not effort:
            raise ValueError("chronology requires native completion")
        self.chronological = chronological
        self.tape = None
        self.depth = depth
        if resume and not depth:
            raise ValueError("history markers require a journal")
        self.resume = resume
        if anchor and depth != 2:
            raise ValueError("invalid anchor history")
        self.anchor = anchor
        if depth:
            from desktop_memory import Timeline

            if not effort:
                raise ValueError("journal requires native completion")
            self.tape = Timeline(depth, anchor=anchor)
        self.codec = FrameCodec()
        self.latest = None
        self.pending = {}
        self.jobs = {}
        self.highest = self.last_frame = 0
        self.received = self.jpeg = 0
        self.overlap = []
        self.sending = None
        self.ending = False
        self.barrier = None

    def offer(self, p):
        key = p["id"]
        idx = p["idx"]
        if (
            self.latest is None
            or idx != self.latest[0]
            or key <= self.highest
            or len(self.jobs) >= 32
            or p.get("draft")
        ):
            raise ValueError("invalid visual transaction")
        parent = p.get("parent")
        if parent is not None and parent != self.highest:
            raise ValueError("invalid parent")
        previous = self.jobs.get(parent)
        expected = None
        superseded = ()
        earlier = ()
        widths = ()
        if any(not job.cancelled and job != previous for job in self.jobs.values()):
            raise ValueError("overlapping goals")
        if previous is not None:
            if (
                previous.cancelled
                or previous.q["idx"] >= idx
                or any(
                    previous.q.get(k) != p.get(k)
                    for k in (
                        "seq",
                        "size",
                        "past",
                        "partial",
                        "goal",
                        "turns",
                        "receipt",
                        "focus",
                        "review",
                        "targets",
                    )
                )
            ):
                raise ValueError("cannot change prompt during a visual update")
            previous.cancelled = True
            expected = previous.prior
            earlier = previous.earlier
            widths = previous.widths
            if self.changes:
                superseded = (*previous.changes, previous.q["idx"])[-self.changes :]
            self.link.send("revise", id=key, parent=parent, frame=idx)
            route = "revise"
        else:
            # Prior result may already have been returned to the screen owner.
            # It is never executed by the owner after local invalidation.
            if self.effort:
                payload = turn_payload(
                    p,
                    self.effort,
                    chronological=self.chronological,
                    allowance=self.allowance,
                    contract=self.contract,
                    headroom=self.headroom,
                )
                if self.changes:
                    payload["changes"] = self.changes
                if self.tape is not None:
                    if "review" in p:
                        # Neither a rejected response nor an unconfirmed DONE is an input.
                        self.tape.clear()
                    if parent is not None:
                        # Parent finished just before the change. Its response
                        # is *not* a completed physical input.
                        self.tape.clear()
                    trail = self.tape.begin(p)
                    expected = [[r.request, r.frame] for r in trail]
                    if (
                        self.contract == "keys"
                        and trail
                        and trail[-1].data == self.latest[1]
                    ):
                        payload["text"] += (
                            f"\nAt frame {idx} the image was byte-identical to the one before your last input."
                        )

                    if trail and self.changes:
                        earlier = tuple(f for prior in trail for f in prior.changes)
                        if self.grouped:
                            widths = tuple(1 + len(prior.changes) for prior in trail)
                    scope = [p["seq"], p["goal"], p["size"], p.get("partial", [])]
                    payload.update(
                        scope=hashlib.sha256(
                            json.dumps(scope, sort_keys=True).encode()
                        ).hexdigest(),
                        depth=self.depth,
                        after=trail[-1].request if trail else 0,
                    )
                    if self.resume:
                        payload["partition"] = "grouped" if self.grouped else "history"
                    if self.anchor:
                        payload["anchor"] = True
            else:
                payload = request([""], self.prompt(p))
                del payload["Options"]
                payload.update(stream_steps=LIMIT, stop=[*BOUNDARIES, "\n"])
            self.link.send("next", id=key, frame=idx, payload=payload)
            route = "fresh" if parent is not None else "next"
        if parent is not None:
            self.wire.send("cancel_ack", id=parent)
        self.highest = key
        self.jobs[key] = Work(
            p,
            self.latest[1],
            route,
            prior=expected,
            changes=superseded,
            earlier=earlier,
            widths=widths,
        )

    def desktop(self, p):
        op = p["event"]
        if self.barrier is not None:
            raise ValueError("desktop advanced during epoch barrier")
        if self.ending:
            raise RuntimeError("closed session")
        if op == "frame":
            idx, sha = p["idx"], p["sha"]
            if idx <= self.last_frame or len(self.pending) >= 32:
                raise ValueError("invalid or blocked camera")
            raw = self.codec.unpack(p)
            payload = {"sha256": sha}
            if not self.latest or self.latest[1] != sha:
                payload["jpeg"] = base64.b64encode(raw).decode()
                self.jpeg += 1
            self.pending[idx] = sha
            self.last_frame = idx
            self.latest = idx, sha
            self.link.send("observe", frame=idx, payload=payload)
            if self.follower:
                self.follower.observe(idx, sha, raw)
        elif op == "ask":
            self.offer(p)
        elif op == "cancel":
            key = p["id"]
            if not 0 < key <= self.highest:
                raise ValueError("unknown cancellation")
            work = self.jobs.get(key)
            offered = False
            if self.tape is not None and key == self.highest:
                # The owner can withdraw a result during its last screen
                # check. MLX may already have replaced the previous tip,
                # even if a step/discard is still in flight here. Restart
                # visual ancestry, not the owner's confirmed input history.
                tip = self.tape.pending
                offered = tip is not None and tip.request == key
                if getattr(self.link, "can_rewind", False):
                    # Only the last unconfirmed proposal can be revoked.
                    # begin() checks the owner's numeric receipt on reuse.
                    self.tape.pending = None
                else:
                    self.tape.clear()
            if offered or (work is not None and not work.cancelled):
                if work is not None:
                    work.cancelled = True
                self.link.active = key
                self.link.interrupt()
                self.link.active = 0
            self.wire.send("cancel_ack", id=key)
        elif op in ("reset", "drain", "end"):
            if self.jobs or self.pending:
                raise ValueError("unfinished transactions")
            if op == "reset":
                if self.tape is not None:
                    self.tape.clear()
                self.codec = FrameCodec()
                self.latest = None
                if getattr(self.link, "can_forget", False):
                    self.barrier = (self.link.frame_cursor, self.link.job_cursor)
                    self.link.send("forget")
                else:
                    self.wire.send("reset_ack")
            elif op == "drain":
                preview = self.follower.flush() if self.follower else {}
                self.wire.send(
                    "drained",
                    **preview,
                    engine={
                        "acks": self.received,
                        "jpeg": self.jpeg,
                        "during": self.overlap,
                    },
                )
                self.received = self.jpeg = 0
                self.overlap = []
            else:
                self.ending = True
                self.link.send("end")
                self.link.conn.send(b"0\r\n\r\n")
        else:
            raise ValueError("unknown command")

    def complete(self, key, work, reason, text=None):
        self.wire.send(
            "result",
            id=key,
            idx=work.q["idx"],
            sha=work.sha,
            reason=reason,
            text=text,
            elapsed=now() - work.start,
            local=now(),
            route=work.route,
            parent=work.q.get("parent"),
            steps=[
                {k: v for k, v in row.items() if k not in ("message", "text")}
                for row in work.parts
            ],
        )
        del self.jobs[key]
        if self.sending == key:
            self.sending = None

    def event(self, p):
        op = p["event"]
        if op == "error":
            raise RuntimeError(
                f"visual request {p.get('id')} failed: status {p.get('status')}"
            )
        if op == "forgotten":
            previous = (p.get("frame", 0), p.get("id", 0))
            if previous != self.barrier or self.jobs or self.pending or self.link.nacks:
                raise ValueError("unconfirmed epoch barrier")
            self.barrier = None
            self.wire.send("reset_ack", cleared=list(previous))
            return
        if self.barrier is not None:
            raise ValueError("response crossed epoch barrier")
        if op == "bye":
            if not self.ending or self.jobs or self.pending or self.link.nacks:
                raise ValueError("unconfirmed close")
            self.wire.send("bye")
            return True
        idx = p["frame"]
        if op == "observed":
            if (
                not self.pending
                or next(iter(self.pending)) != idx
                or self.pending[idx] != p["sha256"]
            ):
                raise ValueError("incorrect receipt")
            self.received += 1
            if self.sending is not None:
                self.overlap.append([self.sending, idx])
            self.wire.send("seen", idx=idx, sha=self.pending.pop(idx))
            return
        key = p["id"]
        work = self.jobs[key]
        if work.q["idx"] != idx or idx in self.pending:
            raise ValueError("incorrect camera reference")
        if op == "conflict" and work.route == "revise" and not work.accepted:
            if self.tape is not None:
                # No authoritative cancel acknowledgement for the parent.
                # Don't infer which version won on the other side.
                self.tape.clear()
            self.complete(key, work, "conflict")
            return
        if op == "accepted" and not work.accepted:
            work.accepted = True
            return
        if not work.accepted:
            raise ValueError("missing admission")
        if op == "discard" and work.cancelled:
            self.complete(key, work, "cancelled")
            return
        if op not in ("step", "result"):
            raise ValueError("unexpected runner event: " + str(op))
        row = p["body"]
        if (
            len(work.parts) >= LIMIT
            or row["step"] != len(work.parts)
            or bool(row["finish"]) != (op == "result")
        ):
            raise ValueError("bad event order")
        if not work.parts:
            self.wire.send(
                "first", id=key, idx=idx, elapsed=now() - work.start, local=now()
            )
        self.sending = key
        if (
            self.allowance
            and op == "result"
            and row.get("work", {}).get("allowance") != self.allowance
        ):
            raise ValueError("unverified allowance")
        if op == "result" and (
            type(row.get("headroom", 0)) is not int
            or row.get("headroom", 0) != self.headroom
            or (
                self.headroom
                and (
                    type(row.get("eval_count")) is not int
                    or not 0 <= row["eval_count"] <= 512 + self.headroom
                )
            )
        ):
            raise ValueError("unverified visual headroom")
        work.parts.append(dict(row, ticket=key))
        if op == "step" and len(work.parts) > 1:
            self.wire.send("progress", id=key, idx=idx, count=len(work.parts))
        if op == "result":
            if work.cancelled:
                self.complete(key, work, "cancelled")
            else:
                answer = read_steps(
                    (json.dumps(r) for r in work.parts),
                    lambda: True,
                    lambda row: None,
                    LIMIT,
                    True,
                )
                if self.changes and row.get("changes") != list(work.changes):
                    raise ValueError("incorrect revised image order")
                if self.changes and row.get("earlier") != (
                    list(work.earlier) if work.prior else None
                ):
                    raise ValueError("incorrect preceding revisions")
                widths = None
                if work.widths:
                    widths = [*work.widths, 1 + len(work.changes)]
                    widths.extend([0] * (3 - len(widths)))
                if row.get("view_groups") != widths:
                    raise ValueError("incorrect temporal group widths")
                if self.tape is not None:
                    if row.get("memory") != work.prior:
                        raise ValueError("incorrect observation history")
                    work.parts[0]["memory"] = work.prior
                    if self.anchor:
                        work.parts[0]["anchor"] = True
                    # No extra copy of the jpeg: the isolated worker pins its
                    # own observation; this side keeps only ticket and frame.
                    if (
                        answer["reason"] == "stop"
                        and row.get("finish") == "eos"
                        and row.get("eos")
                    ):
                        self.tape.offer(
                            work.q,
                            work.sha if self.contract == "keys" else "",
                            answer,
                            changes=work.changes,
                        )
                    else:
                        # MLX only journals complete messages.
                        self.tape.clear()
                self.complete(key, work, answer["reason"], answer["text"])

    def serve(self):
        events = queue.Queue(maxsize=192)
        quit_event = threading.Event()

        def pump(name, read):
            try:
                for msg in read():
                    if quit_event.is_set():
                        return
                    events.put((name, msg), timeout=6)
                    if msg.get("event") in ("end", "bye"):
                        return
                raise EOFError("unexpected close")
            except (
                AttributeError,
                EOFError,
                KeyError,
                OSError,
                ValueError,
                RuntimeError,
                TypeError,
                http.client.HTTPException,
                queue.Full,
            ) as e:
                if not quit_event.is_set():
                    try:
                        events.put(("error", e), timeout=2)
                    except queue.Full:
                        quit_event.set()

        def loopback():
            while True:
                yield self.link.receive()

        readers = [
            threading.Thread(target=pump, args=(name, fn), daemon=True)
            for name, fn in (("desktop", self.wire.events), ("model", loopback))
        ]
        try:
            for t in readers:
                t.start()
            while not quit_event.is_set():
                which, msg = events.get(timeout=75)
                if which == "desktop":
                    self.desktop(msg)
                elif which == "error":
                    raise msg
                elif self.event(msg):
                    return
            raise BufferError("failed to drain camera")
        finally:
            quit_event.set()
            if not self.ending or any(t.is_alive() for t in readers):
                # Unblock a failed read before closing the buffered stream.
                import socket

                try:
                    self.link.conn.sock.shutdown(socket.SHUT_RDWR)
                except (AttributeError, OSError):
                    pass
            self.link.close(abort=True)
            if self.follower:
                self.follower.close()
            for t in readers:
                t.join(2)


def realtime(
    wire,
    port,
    prompt,
    follow,
    *,
    effort=None,
    depth=0,
    resume=False,
    anchor=False,
    changes=0,
    allowance=0,
    grouped=False,
    contract="",
    headroom=0,
):
    from desktop_preview import Follower

    link = VisualSession(
        port, endpoint="converse" if effort else "session", rewind=bool(depth)
    )
    Bridge(
        wire,
        link,
        prompt,
        Follower(port) if follow else None,
        effort=effort,
        depth=depth,
        resume=resume,
        anchor=anchor,
        changes=changes,
        allowance=allowance,
        grouped=grouped,
        contract=contract,
        headroom=headroom,
    ).serve()
