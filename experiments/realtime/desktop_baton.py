"""Portable, bounded observation handoff between *local* desktop adapters.

No hidden state is exported. Only a later receipt from the actuator may
promote a proposal image. Frame identity comes from the camera; image selection
is independent of task contents, correctness and provider outputs.
"""

import base64
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from desktop_audit import ensure, verify

POLICIES = ("off", "recent", "anchor")
ADAPTERS = ("ollama", "compatible", "mlx")


@dataclass(frozen=True)
class View:
    ticket: int
    frame: int
    sha: str
    jpeg: str

    def label(self):
        return [self.ticket, self.frame, self.sha]


class Baton:
    """Owned by one Inbox decode thread. Clear on channel reset or intent change."""

    def __init__(self, policy):
        if policy not in POLICIES:
            raise ValueError("unknown observation policy")
        self.policy = policy
        self.reset()

    def reset(self):
        self.intent = None
        self.past = None
        self.rows = ()
        self.receipt = self.latest = self.frame = self.seq = 0
        self.pending = None

    def start(self, q):
        request, idx, seq, receipt = (q[k] for k in ("id", "idx", "seq", "receipt"))
        if (
            any(type(k) is not int for k in (request, idx, seq, receipt))
            or not self.latest < request
            or not self.frame < idx
            or not self.seq <= seq
            or seq < 1
            or not 0 <= receipt < request
        ):
            raise ValueError("invalid handoff counters")
        state = (q["goal"], tuple(q["size"]))
        past = tuple(q["past"])
        if not isinstance(q["past"], list) or not all(isinstance(p, str) for p in past):
            raise ValueError("unexpected public history")
        if seq != self.seq:
            if receipt:
                raise ValueError("receipt across instructions")
            self.rows = ()
            self.receipt = 0
            self.intent = state
            self.past = past
        elif self.intent != state:
            raise ValueError("unversioned change of goal or display")
        elif receipt != self.receipt:
            if self.pending is None:
                raise ValueError("no completed candidate")
            image, action = self.pending
            if receipt != image.ticket or past != (*self.past, action):
                raise ValueError("candidate not confirmed literally")
            self.receipt = receipt
            self.past = past
            if self.policy == "recent":
                self.rows = (*self.rows[-1:], image)
            elif self.policy == "anchor":
                self.rows = (*self.rows[:1], image)
        elif self.past != past:
            raise ValueError("history advanced without a receipt")
        self.pending = None
        self.latest, self.frame, self.seq = request, idx, seq
        return self.rows

    def offer(self, q, jpeg, answer):
        if (q["id"], q["idx"], q["seq"]) != (
            self.latest,
            self.frame,
            self.seq,
        ) or self.pending:
            raise ValueError("stale or duplicate proposal")
        if answer.get("reason") != "stop" or not isinstance(answer.get("text"), str):
            return
        if not isinstance(jpeg, str) or len(jpeg) > 2**21:
            raise ValueError("invalid image size")
        digest = hashlib.sha256(base64.b64decode(jpeg, validate=True)).hexdigest()
        self.pending = (
            View(self.latest, self.frame, digest, jpeg if self.policy != "off" else ""),
            answer["text"],
        )


class Portable:
    def __init__(self, journal, backend, source_only=False):
        self.journal = journal
        self.backend = backend
        self.source_only = source_only

    def reset_epoch(self):
        self.journal.reset()
        if hasattr(self.backend, "reset_epoch"):
            self.backend.reset_epoch()

    def interrupt(self):
        if hasattr(self.backend, "interrupt"):
            self.backend.interrupt()

    def run(self, q, jpeg, live, progress):
        rows = self.journal.start(q)
        if not live():
            return {"reason": "cancelled", "text": None}

        def stamp(item):
            progress(
                dict(item, receipt=q["receipt"], baton=[row.label() for row in rows])
            )

        if self.source_only:
            if rows:
                raise ValueError("source cannot import views")
            answer = self.backend.run(q, jpeg, live, stamp)
        else:
            answer = self.backend.run(
                q, jpeg, live, stamp, prior_views=tuple(row.jpeg for row in rows)
            )
        if not live():
            return {"reason": "cancelled", "text": None}
        self.journal.offer(q, jpeg, answer)
        return answer


def with_baton(adapters, first, second, after, policy):
    imports = second in ADAPTERS or (
        second == "reference"
        and getattr(adapters.get(second), "accepts_baton", False) is True
    )
    if not imports or (first not in ADAPTERS and (first != "reference" or after != 1)):
        raise ValueError("unsupported observation route")
    journal = Baton(policy)
    return {
        name: Portable(journal, adapters[name], name == first == "reference")
        for name in (first, second)
    }


def evidence(rows, policy):
    """Reconstruct selected images from completed physical events, not the baton."""
    ensure(policy in POLICIES, "unknown policy")
    committed = {}
    asks = {}
    frames = {}
    carried = 0
    proofs = 0
    for _, key, p in rows:
        if key == "frame":
            frames[p["idx"]] = p["sha"]
        if key == "ask":
            earlier = committed.get(p["seq"], [])
            expect = earlier[-1][0] if earlier else 0
            ensure(p.get("receipt") == expect, "bad receipt")
            selected = earlier[-2:]
            if policy == "anchor" and len(earlier) > 2:
                selected = [earlier[0], earlier[-1]]
            if policy == "off":
                selected = []
            asks[p["id"]] = (p, selected)
        if key == "result":
            q, expected = asks[p["id"]]
            progress = p.get("steps", [])
            ensure(p["reason"] != "stop" or progress, "unattributed completion")
            if (
                progress
                and progress[-1].get("adapter") == "mlx"
                and p["reason"] in ("stop", "length")
            ):
                from desktop_window import verify_window

                verify_window(
                    progress, [row[-1] for row in expected] + [frames[q["idx"]]]
                )
            for stamp in progress:
                ensure(
                    stamp["receipt"] == q["receipt"] and stamp["baton"] == expected,
                    "wrong transferred image",
                )
            if progress:
                proofs += 1
                carried += len(expected)
        if key == "executed":
            q, _ = asks[p["id"]]
            ensure(q["seq"] == p["seq"], "unrelated execution")
            committed.setdefault(q["seq"], []).append(
                [q["id"], q["idx"], frames[q["idx"]]]
            )
    return {"stamped": proofs, "earlier_views": carried}


def audit(path):
    from desktop_handoff import audit as check_route

    path = Path(path)
    check_route(path)
    setting = json.loads((path / "backend.json").read_text())["carry"]
    results = {}
    for log in sorted(path.glob("*/events.jsonl")):
        verify(log.parent)
        results[log.parent.name] = evidence(
            [json.loads(line) for line in log.read_text().splitlines()], setting
        )
    ensure(results, "no sessions")
    Path(str(path) + ".baton.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        setting,
        len(results),
        sum(v["stamped"] for v in results.values()),
        sum(v["earlier_views"] for v in results.values()),
    )


def run(
    host,
    port,
    binary,
    tag,
    policy,
    first,
    second,
    after="1",
    reference=None,
    resume="0",
):
    from desktop_handoff import run as switch

    switch(
        host,
        port,
        binary,
        tag,
        first,
        second,
        after,
        reference,
        carry=policy,
        resume=int(resume),
    )


if __name__ == "__main__":
    {"run": run, "audit": audit}[sys.argv[1]](*sys.argv[2:])
