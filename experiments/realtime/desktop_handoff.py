"""Change the inference adapter at a predeclared action boundary.

The adapters never see one another's result stream, hidden caches or
tentative output. They receive an ordinary snapshot of the same public
history. No automatic retries, trigger on failure or application-specific
router. An uncompleted action is not delivered or used for routing.
"""

import base64
import contextlib
import hashlib
import json
import socket
import sys
from pathlib import Path

from bench import OUT, ask, power, server
from desktop_alternate import Alternate
from desktop_chat import OllamaChat
from desktop_compatible import Compatible
from desktop_node import Inbox
from desktop_wire import Wire


def public(q, sha):
    # Exclude the case name, provider, expected output and session fixtures.
    envelope = {
        "frame": q["idx"],
        "image": sha,
        "previous": q["past"],
        "partial": q.get("partial", []),
        "goal": q["goal"],
        "size": q["size"],
        "revision": q["seq"],
        "request": q["id"],
    }
    return hashlib.sha256(
        json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class Handoff:
    def __init__(self, adapters, first, second, after=1, *, resume=0):
        if not 1 <= after <= 20 or first == second:
            raise ValueError("invalid handoff")
        if type(resume) is not int or (resume and not after < resume <= 40):
            raise ValueError("invalid return boundary")
        self.resume = resume
        self.lanes = ((first, adapters[first]), (second, adapters[second]))
        self.after = after

    def reset_epoch(self):
        for _, backend in self.lanes:
            if hasattr(backend, "reset_epoch"):
                backend.reset_epoch()

    def interrupt(self):
        # There is only one decoder thread. An idle adapter has no ticket.
        for _, backend in self.lanes:
            if hasattr(backend, "interrupt"):
                backend.interrupt()

    def run(self, q, jpeg, live, progress):
        sha = hashlib.sha256(base64.b64decode(jpeg, validate=True)).hexdigest()
        state = public(q, sha)
        n = len(q["past"])
        name, adapter = self.lanes[
            int(n >= self.after and (not self.resume or n < self.resume))
        ]

        def stamped(item):
            progress(dict(item, adapter=name, envelope=state, prior=n))

        answer = adapter.run(q, jpeg, live, stamped)
        if public(q, sha) != state:
            raise ValueError("provider edited the history")
        if not live():
            return {"reason": "cancelled", "text": None}
        return answer


class FreshReference(Alternate):
    def reset_epoch(self):
        # Each disposable application needs an empty model conversation. Load
        # lazily only when the boundary is reached; release the previous one.
        self.close()
        self.reset_needed = True


class ReplayReference(FreshReference):
    """Stateless consumer of the public observation journal.

    The reference natively retains prior prompts. Use a fresh context per
    request even when the journal is disabled: otherwise retracting a
    proposal, or limiting the imported history, would be impossible.
    """

    accepts_baton = True
    offset = 0

    def prefill(self, idx, **fields):
        super().prefill(idx + self.offset if idx else 0, **fields)

    def run(self, q, jpeg, live, progress, *, prior_views=()):
        if not isinstance(prior_views, tuple) or len(prior_views) > 2:
            raise ValueError("expected at most two prior views")
        if any(
            not isinstance(img, str) or not 0 < len(img) <= 2**21 for img in prior_views
        ):
            raise ValueError("invalid prior view")
        self.offset = 0
        if not live() or not self.reset(live):
            return {"reason": "cancelled", "text": None}
        try:
            for index, img in enumerate(prior_views, 1):
                if not live():
                    return {"reason": "cancelled", "text": None}
                path = self.directory / f"prior{index}.jpg"
                path.write_bytes(base64.b64decode(img, validate=True))
                self.prefill(index, image=str(path))
            self.offset = len(prior_views)
            return super().run(q, jpeg, live, progress)
        finally:
            self.offset = 0
            self.reset_needed = True
            self.close()


def run(
    host,
    port,
    binary,
    tag,
    first,
    second,
    after="1",
    reference=None,
    *,
    carry=None,
    resume=0,
):
    if resume and (carry is None or first == "reference"):
        raise ValueError("return requires a portable source and a receipt log")
    if "AC Power" not in power():
        raise RuntimeError("requires AC")
    with contextlib.ExitStack() as stack:
        api = stack.enter_context(server(binary, tag, 32 << 20))
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        adapters = {
            "ollama": OllamaChat(api, "low", ceiling=512),
            "compatible": Compatible(api, effort="low", ceiling=512),
        }
        if "mlx" in (first, second):
            from desktop_window import Window
            from direct import runnerport

            adapters["mlx"] = stack.enter_context(
                contextlib.closing(Window.connect(runnerport(tag)))
            )
        if reference is not None and "reference" in (first, second):
            implementation = (
                ReplayReference
                if carry is not None and second == "reference"
                else FreshReference
            )
            adapters["reference"] = stack.enter_context(
                contextlib.closing(implementation(Path(reference).resolve()))
            )
        if carry is not None:
            from desktop_baton import with_baton

            adapters = with_baton(adapters, first, second, int(after), carry)
        switched = Handoff(adapters, first, second, int(after), resume=resume)
        with socket.create_connection((host, int(port)), timeout=20) as sock:
            wire = Wire(sock)
            wire.send(
                "ready",
                backend="Inkling / MiniCPM-o"
                if "reference" in (first, second)
                else "Inkling",
                binary=binary,
                mode="handoff-extended",
                first=first,
                second=second,
                after=int(after),
                **({"resume": resume} if resume else {}),
                **({"carry": carry} if carry is not None else {}),
            )
            Inbox(wire, switched).serve()


def audit(path):
    from desktop_audit import ensure, verify

    path = Path(path)
    backend = json.loads((path / "backend.json").read_text())
    ensure(
        backend["mode"] == "handoff-extended" and backend["first"] != backend["second"],
        "wrong backend",
    )
    results = []
    for logfile in sorted(path.glob("*/events.jsonl")):
        info = verify(logfile.parent)
        asks = {}
        frames = {}
        used = []
        for line in logfile.read_text().splitlines():
            _, k, p = json.loads(line)
            if k == "frame":
                frames[p["idx"]] = p["sha"]
            elif k == "ask":
                asks[p["id"]] = p
            elif k == "result":
                q = asks[p["id"]]
                n = len(q["past"])
                back = backend.get("resume", 0)
                adapter = backend[
                    "first"
                    if n < backend["after"] or (back and n >= back)
                    else "second"
                ]
                key = public(q, frames[q["idx"]])
                if p.get("steps"):
                    ensure(
                        all(
                            (r["adapter"], r["envelope"], r["prior"])
                            == (adapter, key, n)
                            for r in p["steps"]
                        ),
                        "wrong envelope",
                    )
                    used.append(adapter)
                else:
                    ensure(p["reason"] != "stop", "unstamped")
        results.append(
            {
                "case": info["case"],
                "steps": used,
                "outcome": info["closed"],
                "stale": info["after_cancel"],
            }
        )
    print(
        backend["first"],
        "to",
        backend["second"],
        "handoffs",
        sum(len(set(r["steps"])) == 2 for r in results),
        "of",
        len(results),
        "stale",
        sum(r["stale"] for r in results),
    )
    Path(str(path) + ".handoff.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    {"run": run, "audit": audit}[sys.argv[1]](*sys.argv[2:])
