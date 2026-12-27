"""Optional draft calculation in the isolated local runner.

A preview has no execution permission and cannot emit token messages. The
owner must issue an ordinary ask *after* commit, on a later fresh frame.
A preview and that ask may share an ID only if all model inputs, including
the exact JPEG, have remained identical. No natural language comparisons.
"""

from dataclasses import dataclass

from continuation import BOUNDARIES
from desktop_reactive import LIMIT, Bridge, Work, turn_payload
from desktop_session import VisualSession
from direct import request


def identical(a, b):
    return all(
        a.get(k) == b.get(k)
        for k in ("size", "goal", "past", "partial", "turns", "focus")
    )


@dataclass
class Candidate:
    q: dict
    sha: str
    payload: dict
    admitted: bool = False
    status: str = "staging"


class ReserveBridge(Bridge):
    def __init__(self, wire, link, prompt, *, effort=None, chronological=False):
        super().__init__(wire, link, prompt, effort=effort, chronological=chronological)
        self.candidates = {}
        self.reserved = None

    def encode(self, p):
        if self.effort:
            return turn_payload(p, self.effort, chronological=self.chronological)
        payload = request([""], self.prompt(p))
        del payload["Options"]
        payload.update(stream_steps=LIMIT, stop=[*BOUNDARIES, "\n"])
        return payload

    def desktop(self, p):
        op = p["event"]
        if self.ending:
            raise ValueError("session ended")
        key = p.get("id")
        if op == "reserve":
            if (
                self.reserved is not None
                or self.latest is None
                or key <= self.highest
                or p["idx"] != self.latest[0]
                or p["sha"] != self.latest[1]
                or not p["goal"].strip()
                or any(not w.cancelled for w in self.jobs.values())
                or len(self.candidates) + len(self.jobs) >= 32
            ):
                raise ValueError("invalid draft")
            candidate = Candidate(p, self.latest[1], self.encode(p))
            self.link.send("stage", id=key, frame=p["idx"], payload=candidate.payload)
            self.candidates[key] = candidate
            self.highest = self.reserved = key
            return
        if op == "withdraw":
            if self.reserved != key:
                raise ValueError("wrong withdrawal")
            self.candidates[key].status = "withdrawn"
            self.reserved = None
            self.link.active = key
            self.link.interrupt()
            self.link.active = 0
            return
        if self.reserved is not None:
            if op == "frame" and p["sha"] != self.candidates[self.reserved].sha:
                raise ValueError("missing draft withdrawal")
            if op == "ask":
                if key != self.reserved:
                    raise ValueError("overlapping draft")
                candidate = self.candidates[key]
                old = candidate.q
                payload = self.encode(p)
                if (
                    p.get("reserved_idx") != old["idx"]
                    or p["idx"] <= old["idx"]
                    or p["seq"] != old["seq"] + 1
                    or not identical(old, p)
                    or p.get("parent") is not None
                    or candidate.payload != payload
                    or self.latest != (p["idx"], candidate.sha)
                    or p.get("draft")
                ):
                    raise ValueError("changed speculative input")
                self.link.send("commit", id=key, frame=p["idx"], payload=payload)
                self.jobs[key] = Work(p, candidate.sha, "held")
                candidate.status = "committing"
                self.reserved = None
                return
        elif op == "ask" and p.get("reserved_idx") is not None:
            raise ValueError("missing preview")
        if op in ("reset", "drain", "end") and self.candidates:
            raise ValueError("unresolved preview")
        return super().desktop(p)

    def event(self, p):
        key = p.get("id")
        if key not in self.candidates:
            return super().event(p)
        candidate = self.candidates[key]
        event = p["event"]
        frame = p["frame"]
        if event == "committed":
            if (
                candidate.status != "committing"
                or not candidate.admitted
                or frame != self.jobs[key].q["idx"]
                or frame in self.pending
                or p["sha256"] != candidate.sha
            ):
                raise ValueError("unexpected commit")
            candidate.status = "released"
            self.jobs[key].accepted = True
            return
        if frame != candidate.q["idx"]:
            raise ValueError("bad draft reference")
        if event == "accepted" and not candidate.admitted:
            candidate.admitted = True
            return
        if not candidate.admitted:
            raise ValueError("no admission")
        if event == "discard" and candidate.status == "withdrawn":
            self.wire.send("retired", id=key, idx=frame)
            del self.candidates[key]
            return
        if (
            event in ("working", "staged")
            and "body" not in p
            and candidate.status != "released"
        ):
            return
        if candidate.status != "released" or event not in ("step", "result", "discard"):
            raise ValueError("unauthorized proposal")
        # 'frame' remains available in the workstation's reserved_idx.
        # The action authorization refers to the subsequent identical view.
        normalized = dict(p, frame=self.jobs[key].q["idx"])
        closed = super().event(normalized)
        if event != "step":
            del self.candidates[key]
        return closed


def run(wire, port, prompt, effort, *, chronological=False):
    link = VisualSession(port, endpoint="converse" if effort else "session")
    ReserveBridge(
        wire, link, prompt, effort=effort, chronological=chronological
    ).serve()
