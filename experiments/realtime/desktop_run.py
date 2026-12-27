"""Controlled desktop evaluation. Only the goal and the framebuffer reach the backend."""

import hashlib
import io
import json
import queue
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from desktop_actions import parse, perform
from desktop_cases import PAIRS, VALIDATION
from desktop_continuity import TypingPermit
from desktop_flow import Flight
from desktop_input import Permit, TextInput
from desktop_lab import SIZE, guest
from desktop_scene import Scene, Standby
from desktop_wire import FrameCodec, Outbox, Wire

DEV = {
    "note": (
        "text",
        {"note.txt": "Borrador 27\n"},
        "Reemplazá todo el texto por Navidad 27 y guardá el archivo.",
    ),
    "sum": (
        "calc",
        {},
        "Calculá 73 + 48 en la calculadora y dejá el resultado visible.",
    ),
    "folder": ("files", {}, "Creá una carpeta llamada Nieve en esta ubicación."),
    "rename": (
        "files",
        {"mora.txt": "5\n", "lago.txt": "6\n"},
        "Renombrá el archivo de la derecha a sol.txt conservando el otro archivo.",
    ),
    "formula": (
        "sheet",
        {},
        "Ingresá en la celda A1 la fórmula =17*6 y confirmala. Dejá visible el resultado.",
    ),
    "revise": (
        "text",
        {"note.txt": "Inicio\n"},
        "Reemplazá el contenido por Diciembre y guardá el archivo.",
        "Cambio de orden. Reemplazá todo por Enero y guardá el archivo.",
    ),
}
clock = time.monotonic


class Lab:
    def __init__(self, wire, path, width, budget, *, source=guest, watch=False):
        self.wire = wire
        self.source = source
        self.watch = watch
        self.typing_watch = False
        self.out = Outbox(wire)
        self.path = path
        self.size = (width, width * 3 // 4)
        self.jobs = self.idx = 0
        self.budget = budget
        self.rx = queue.Queue()
        self.start = clock()
        self.connected = threading.Event()
        self.connected.set()
        self.recv = threading.Thread(target=self.receive, daemon=True)
        self.recv.start()

    def receive(self):
        try:
            for p in self.wire.events():
                self.rx.put((clock(), p))
        finally:
            self.connected.clear()
            self.rx.put((clock(), {"event": "disconnect"}))

    def get(self, expected):
        _, p = self.rx.get(timeout=60)
        if p["event"] != expected:
            raise RuntimeError((expected, p))
        return p

    def trial(
        self,
        name,
        program,
        fixtures,
        goal,
        revision=None,
        reference=None,
        *,
        channel=None,
        interactive=False,
        standby=False,
        pulse=False,
        announce_focus=False,
    ):
        if pulse and not standby:
            raise ValueError("pulse requires explicit standing authorization")
        renew = getattr(self, "renew_draft", False)
        if renew:
            from desktop_rearm import Renewal

            if not (
                self.watch and getattr(self, "reserve", False) and channel is not None
            ):
                raise ValueError(
                    "draft renewal needs a watched, editable reserve session"
                )
        if standby and not (interactive and self.watch and channel is not None):
            raise ValueError(
                "standing goals require a live, revocable channel and --watch"
            )
        path = self.path / name
        with (
            self.source(
                path,
                program,
                fixtures,
                **({"reference": reference} if reference is not None else {}),
            ) as screen,
            (path / "events.jsonl").open("x") as f,
            ThreadPoolExecutor(
                max_workers=1, thread_name_prefix="physical-input"
            ) as actor,
        ):
            if announce_focus and getattr(screen, "focus_policy", None) != "pointer":
                raise ValueError("display does not promise pointer focus")

            def log(event, **kw):
                print(
                    json.dumps([clock() - self.start, event, kw], ensure_ascii=False),
                    file=f,
                    flush=True,
                )

            self.out.send("reset")
            ack = self.get("reset_ack")
            start = clock()
            epoch = {}
            if interactive:
                # Local evidence only. Correlate operator events recorded by
                # another Ubuntu process without estimating a network offset.
                epoch["monotonic_origin"] = self.start
            if "cleared" in ack:
                mark = ack["cleared"]
                if (
                    not isinstance(mark, list)
                    or len(mark) != 2
                    or any(type(n) is not int or n < 0 for n in mark)
                    or mark[0] != self.idx
                    or mark[1] > self.jobs
                ):
                    raise ValueError("wrong epoch watermark")
                epoch["cleared"] = mark
            detail = getattr(self, "detail", False)
            if detail:
                if not self.watch or getattr(self, "cadence", False):
                    raise ValueError("detail requires scene or cycle monitoring")
                epoch["detail"] = True
            if getattr(self, "cycle", False):
                epoch["cycle"] = True
            if getattr(self, "stripe", False):
                if not detail or not epoch.get("cycle"):
                    raise ValueError("narrow phases require both monitors")
                epoch["stripe"] = True
            review = None
            orient = getattr(self, "orient", False)
            targets = None
            if orient:
                from desktop_reflect import valid_card

                if not getattr(self, "reflect", False):
                    raise ValueError("orientation needs review")
                epoch["orient"] = True
            if getattr(self, "reflect", False):
                from desktop_reflect import Review

                if interactive or channel is not None or revision or not self.watch:
                    raise ValueError("review needs a single monitored request")
                review = Review()
                epoch["reflect"] = True
            log("goal", goal=goal, size=self.size, **epoch)
            control = channel or TextInput()
            dialogue = None
            if getattr(self, "dialogue", False):
                from desktop_dialogue import Dialogue

                dialogue = Dialogue()
            if channel is None:
                control.submit("commit", goal)
            seq = 0
            steps = 0
            delivered = (0, 0)
            past = []
            partial = []
            codec = FrameCodec()
            active = None
            terminal = None
            paused_at = None
            physical = None
            cancelled = set()
            awaiting = set()
            flight = Flight()
            scene = Scene(detail=detail) if self.watch else None
            if getattr(self, "cadence", False):
                from desktop_cadence import Cadence

                if not self.watch or not getattr(self, "native_revision", False):
                    raise ValueError("cadence requires observed revisions")
                scene = Cadence()
            if getattr(self, "cycle", False):
                from desktop_cycle import Cycle

                if (
                    not self.watch
                    or not getattr(self, "native_revision", False)
                    or getattr(self, "cadence", False)
                ):
                    raise ValueError(
                        "cycle requires observed revisions without cadence"
                    )
                if epoch.get("stripe"):
                    from desktop_stripe import StripeCycle

                    scene = StripeCycle()
                else:
                    scene = Cycle(detail=detail)
            sleeping = None
            latest = None
            waiting_acks = set()
            pending_draft = False
            drafts = set()
            proposal = None
            skipped = 0
            delay_until = None
            reserved = None
            retiring = set()
            renewal = None

            def withdraw(reason):
                nonlocal reserved
                if reserved is not None:
                    key = reserved["id"]
                    self.out.send("withdraw", id=key)
                    log("withdraw", id=key, reason=reason)
                    retiring.add(key)
                    reserved = None

            def revoke(reason, goal, *, joined=False, **info):
                nonlocal active
                if active is not None:
                    if not joined:
                        self.out.send("cancel", id=active)
                    cancelled.add(active)
                    waiting_acks.add(active)
                    log("revision", id=active, goal=goal, reason=reason, **info)
                    active = None

            due = start
            ask_at = start + 0.2
            deadline = 900 if interactive else getattr(self, "timeout", 120)
            while clock() - start < deadline + (10 if interactive else 0):
                now = clock()
                status = flight.transition(now)
                if status:
                    log(
                        status,
                        outstanding=len(flight.pending),
                        proof=flight.proof - self.start,
                    )
                    if status == "stalled":
                        sleeping = None
                        revoke("link", goal)
                        withdraw("link")
                        renewal = None
                        delay_until = None
                        if physical:
                            terminal = "offline"
                if interactive and now - start >= deadline and terminal != "stopped":
                    control.stop()
                if physical and physical[0].done():
                    future, event_id, raw, op, grant = physical
                    physical = None
                    if future.result():
                        past.append(raw)
                        delivered = (grant.seq, event_id)
                        log("executed", id=event_id, **grant.measurements(self.start))
                        if op == "DONE" and control.current(grant.seq):
                            if dialogue is not None:
                                dialogue.close(grant.seq, goal, event_id, len(past))
                            terminal = "done"
                    else:
                        if grant.count:
                            mark = {"after": len(past), "op": op, "events": grant.count}
                            if op == "TYPE":
                                mark["sent"] = parse(raw, self.size).args[0][
                                    : grant.characters
                                ]
                            partial.append(mark)
                        log(
                            "interrupted", id=event_id, **grant.measurements(self.start)
                        )
                        if (
                            isinstance(grant, TypingPermit)
                            and grant.tripped is not None
                            and control.current(grant.seq)
                            and not terminal
                        ):
                            terminal = "scene-cut"
                    ask_at = clock() + 0.40
                for edit in control.changes():
                    renewal = None
                    sleeping = None
                    revoke("text", edit.text)
                    if (
                        edit.kind != "commit"
                        or reserved is not None
                        and (
                            reserved["goal"] != edit.text
                            or edit.seq != reserved["seq"] + 1
                        )
                    ):
                        withdraw("text")
                    delay_until = (
                        edit.received + 0.32
                        if getattr(self, "reserve", False)
                        and edit.kind == "draft"
                        and edit.text.strip()
                        else None
                    )
                    seq = edit.seq
                    pending_draft = bool(
                        getattr(self, "stage_text", False)
                        and edit.kind == "draft"
                        and edit.text.strip()
                    )
                    log(
                        "input",
                        seq=seq,
                        kind=edit.kind,
                        text=edit.text,
                        received=edit.received - self.start,
                    )
                    goal = edit.text
                    ask_at = max(ask_at, now)
                    if edit.kind == "stop":
                        terminal = "stopped"
                    elif channel is not None and steps < self.budget:
                        terminal = None
                if (
                    interactive
                    and terminal in ("done", "invalid", "unfinished", "scene-cut")
                    and steps < self.budget
                ):
                    paused_at = seq
                    mode = {}
                    if (
                        standby
                        and terminal == "done"
                        and not flight.offline
                        and control.current(seq)
                        and latest is not None
                    ):
                        sleeping = Standby(*latest, pulse=pulse, detail=detail)
                        mode["observe"] = sleeping.idx
                        if pulse:
                            mode["pulse"] = True
                    log("idle", seq=seq, reason=terminal, **mode)
                    terminal = None
                if (
                    terminal
                    and not physical
                    and not awaiting
                    and now > ask_at + 0.15
                    and not flight.pending
                    and not waiting_acks
                    and not retiring
                    and reserved is None
                ):
                    if self.follow or getattr(self, "feed", False):
                        self.out.send("drain")
                        summary = self.get("drained")
                        summary.pop("event")
                        if "engine" in summary:
                            log("engine", **summary.pop("engine"))
                        if summary:
                            log("preview", **summary)
                    log("end", reason=terminal, steps=steps)
                    break
                if now >= due and (not terminal or now <= ask_at + 0.20):
                    captured = clock()
                    img = screen.image()
                    if img.size != self.size:
                        img = img.resize(self.size)
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=91)
                    data = buf.getvalue()
                    sha = hashlib.sha256(data).hexdigest()
                    if reserved is not None and (
                        sha != reserved["sha"] or not flight.room()
                    ):
                        if (
                            renew
                            and renewal is None
                            and flight.room()
                            and seq == reserved["seq"]
                            and sha != reserved["sha"]
                        ):
                            # A previous command cannot become current again, even on
                            # A -> B -> A. The next attempt gets a fresh id and frame.
                            renewal = Renewal(seq, captured)
                        withdraw("frame")
                    if not (path / (sha + ".jpg")).exists():
                        (path / (sha + ".jpg")).write_bytes(data)
                    due = max(due + 0.1, captured + 0.05)
                    if not flight.room():
                        renewal = None
                        skipped += 1
                        log(
                            "local_frame",
                            idx=f"L{skipped}",
                            captured=captured - self.start,
                            sha=sha,
                            outstanding=len(flight.pending),
                        )
                        continue
                    packet = codec.pack(data)
                    self.idx += 1
                    flight.sent(self.idx, sha, captured)
                    self.out.send("frame", idx=self.idx, sha=sha, **packet)
                    log(
                        "frame",
                        idx=self.idx,
                        sha=sha,
                        captured=captured - self.start,
                        repeat=not packet,
                        payload=len(packet.get("z", packet.get("jpeg", ""))),
                    )
                    parent = None
                    if standby:
                        latest = (self.idx, sha, data)
                        if sleeping and paused_at == seq and control.current(seq):
                            changed = sleeping.observe(
                                self.idx, sha, data, captured - self.start
                            )
                            if changed:
                                log("wake", seq=seq, **changed)
                                sleeping = None
                                paused_at = None
                                if pulse:
                                    # DONE delivered no keys. The first frame
                                    # can expire before the usual settle time.
                                    ask_at = captured
                    repeat = renewal is not None and renewal.ready(seq, sha, captured)
                    if (
                        (
                            repeat
                            or (delay_until is not None and captured >= delay_until)
                        )
                        and not terminal
                        and captured >= ask_at
                        and not physical
                        and not flight.offline
                        and active is None
                        and not retiring
                        and reserved is None
                        and not awaiting
                    ):
                        self.jobs += 1
                        reserved = {
                            "id": self.jobs,
                            "seq": seq,
                            "idx": self.idx,
                            "size": self.size,
                            "goal": goal,
                            "past": past.copy(),
                            "partial": partial.copy(),
                            "sha": sha,
                        }
                        if announce_focus:
                            reserved["focus"] = screen.focus_policy
                        if dialogue is not None:
                            reserved["turns"] = dialogue.earlier(seq)
                        self.out.send("reserve", **reserved)
                        log("reserve", **reserved)
                        if repeat:
                            renewal.issued()
                        delay_until = None
                    if scene and active is not None and active not in drafts:
                        shift = scene.change(self.idx, sha, data, captured)
                        if shift:
                            if (
                                getattr(self, "native_revision", False)
                                and not terminal
                                and not physical
                                and not flight.offline
                                and control.current(seq)
                            ):
                                parent = active
                            revoke("scene", goal, joined=parent is not None, **shift)
                    if parent is not None or (
                        not terminal
                        and not flight.offline
                        and (not scene or captured >= scene.blocked_until)
                        and active is None
                        and not physical
                        and paused_at != seq
                        and (
                            pending_draft or captured >= ask_at and control.current(seq)
                        )
                    ):
                        if reserved is None:
                            self.jobs += 1
                        active = self.jobs
                        awaiting.add(active)
                        args = {
                            "id": active,
                            "seq": seq,
                            "idx": self.idx,
                            "size": self.size,
                            "goal": goal,
                            "past": past.copy(),
                            "partial": partial.copy(),
                        }
                        if targets is not None:
                            args["targets"] = targets
                        if review and review.pending:
                            args["review"] = review.pending
                        if announce_focus:
                            args["focus"] = screen.focus_policy
                        if dialogue is not None:
                            args["turns"] = dialogue.earlier(seq)
                        if getattr(self, "receipts", False) or getattr(
                            self, "native_revision", False
                        ):
                            # Public action watermark, not a decision hint. A
                            # freshly displayed result is not an execution.
                            args["receipt"] = delivered[1] if delivered[0] == seq else 0
                        if parent is not None:
                            args["parent"] = parent
                        if reserved is not None:
                            args["reserved_idx"] = reserved["idx"]
                            reserved = None
                        if pending_draft:
                            args["draft"] = True
                            drafts.add(active)
                            pending_draft = False
                        elif scene:
                            scene.start(self.idx, sha, data)
                        self.out.send("ask", **args)
                        log("prime" if active in drafts else "ask", **args)
                # A completed generation can be faster than the camera. In
                # watch mode, do not let it win a race with the first view
                # sampled after its receipt. Edits and disconnects still
                # take priority. Retain at most one complete proposal.
                if proposal and (
                    active != proposal[2]["id"]
                    or self.idx > proposal[0]
                    and getattr(scene, "ready", True)
                ):
                    pending_at, at, p = proposal
                    proposal = None
                    p["wait_frame"] = pending_at
                    p["check_frame"] = self.idx
                else:
                    try:
                        at, p = self.rx.get(
                            timeout=min(0.05, max(0.002, due - clock()))
                        )
                    except queue.Empty:
                        continue
                    if (
                        scene
                        and p["event"] == "result"
                        and p["reason"] == "stop"
                        and p["id"] == active
                        and active not in drafts
                    ):
                        if proposal:
                            raise ValueError("duplicate physical proposal")
                        proposal = (self.idx, at, p)
                        continue
                kind = p.pop("event")
                log(kind, rx=at - self.start, **p)
                if kind == "seen":
                    flight.seen(p["idx"], p["sha"])
                elif kind == "cancel_ack":
                    waiting_acks.remove(p["id"])
                elif kind == "retired":
                    retiring.remove(p["id"])
                elif kind == "first" and revision and p["id"] == active:
                    control.submit("commit", revision)
                    revision = None
                elif kind == "result":
                    awaiting.remove(p["id"])
                    if p["id"] in cancelled:
                        log("discard", id=p["id"])
                        continue
                    if p["id"] != active:
                        raise ValueError("unsolicited result")
                    if active in drafts:
                        if (
                            p["reason"] != "prepared"
                            or p.get("text") is not None
                            or p.get("steps")
                            or not p.get("stage", {}).get("text_prefix")
                        ):
                            raise RuntimeError("refusing non-prefill draft result")
                        active = None
                        continue
                    print(
                        name,
                        steps,
                        repr(p["text"]),
                        p["reason"],
                        round(p.get("elapsed", 0), 3),
                        flush=True,
                    )
                    if not control.current(seq):
                        log("superseded", id=active)
                        active = None
                        continue
                    if p["reason"] == "error":
                        raise RuntimeError(p["text"])
                    if orient and targets is None:
                        if p["reason"] == "stop" and valid_card(p["text"]):
                            targets = p["text"]
                            review.pending = None
                            log("orientation", id=active)
                        elif (
                            getattr(self, "reread", False)
                            and steps == 0
                            and p["reason"] == "length"
                            and review.inspect(p, self.size)
                        ):
                            log("reconsider", id=active, review=review.pending)
                        else:
                            terminal = "unfinished"
                    elif (
                        review
                        and steps + 1 < self.budget
                        and review.inspect(p, self.size)
                    ):
                        log("reconsider", id=active, review=review.pending)
                    elif p["reason"] != "stop":
                        terminal = "unfinished"
                    else:
                        try:
                            action = parse(p["text"], self.size)
                        except ValueError:
                            terminal = "invalid"
                        else:
                            real = action
                            if action.op in (
                                "MOVE",
                                "DOUBLE",
                                "CLICK",
                                "RIGHT",
                                "DRAG",
                            ):
                                real = type(action)(
                                    action.op,
                                    tuple(
                                        v * SIZE[j % 2] // self.size[j % 2]
                                        for j, v in enumerate(action.args)
                                    ),
                                )
                            log("execute", id=active, op=real.op, args=real.args)
                            connected = flight.lease(self.connected.is_set)
                            actuator = getattr(screen, "actor", screen)
                            if real.op == "TYPE" and self.typing_watch:
                                grant = TypingPermit(
                                    control,
                                    seq,
                                    connected,
                                    img,
                                    actuator.image,
                                    len(real.args[0]),
                                )
                            else:
                                grant = Permit(control, seq, connected)
                            future = actor.submit(
                                perform,
                                actuator,
                                real,
                                grant,
                            )
                            physical = (future, active, p["text"], real.op, grant)
                    active = None
                    steps += 1
                    if steps >= self.budget:
                        terminal = terminal or "budget"
                    ask_at = clock() + 0.40
                elif kind not in ("first", "bound", "progress"):
                    raise RuntimeError(kind)
            else:
                raise TimeoutError(name)

    def run(self, cases):
        ready = self.get("ready")
        self.timeout = 300 if ready["mode"].endswith(("extended", "tool-low")) else 120
        self.follow = ready["mode"].startswith("follow-")
        self.receipts = ready.get("carry") is not None
        self.stage_text = ready["mode"].removeprefix("follow-") == "weave"
        name = ready["mode"].removeprefix("follow-")
        from desktop_contract import capacity, select

        name, _ = capacity(name)
        contract, name = select(name)
        if "-cap" in name:
            from desktop_node import split_allowance

            name, _ = split_allowance(name)
        self.dialogue = name in ("reserve-dialogue", "reserve-dialogue-minimal")
        self.reserve = name in (
            "reserve",
            "reserve-minimal",
            "reserve-low",
            "reserve-timeline",
            "reserve-timeline-minimal",
            "reserve-dialogue",
            "reserve-dialogue-minimal",
        )
        self.native_revision = (
            self.reserve
            or name.startswith(("journal", "motion", "reason-fine-"))
            or name
            in (
                "revise",
                "reason",
                "reason-minimal",
                "reason-none",
            )
        )
        if name.startswith(("reason", "journal", "motion")) or self.reserve:
            self.timeout = 300
        self.feed = (
            self.stage_text
            or name == "relay"
            or self.native_revision
            or name
            in (
                "revise",
                "warm",
                "lens",
                "feed",
                "feed-lead",
            )
        )
        print(ready, flush=True)
        (self.path / "backend.json").write_text(json.dumps(ready))
        if len(cases) == 2 and cases[0] in ("live", "standing", "pulse"):
            program = cases[1]
            fixtures = {"note.txt": "Borrador\n"}
            reference = None
            if program == "mesa":
                from desktop_tandem import pair

                self.source = pair
                program = "counter"
                fixtures = {
                    "abril.txt": "Hoja de ensayo\n",
                    "Caja": {"pieza.txt": "Cartón\n"},
                }
                reference = "Borrador\n"
            channel = TextInput()
            threading.Thread(
                target=channel.read, args=(sys.stdin,), daemon=True
            ).start()
            self.trial(
                "live",
                program,
                fixtures,
                "",
                reference=reference,
                channel=channel,
                interactive=True,
                announce_focus=bool(contract and cases[1] == "mesa"),
                standby=cases[0] in ("standing", "pulse"),
                pulse=cases[0] == "pulse",
            )
        else:
            for name in cases:
                self.trial(name, *(DEV | VALIDATION | PAIRS)[name])
        self.out.send("end")
        self.get("bye")
        self.out.close()
        self.recv.join(6)
        if self.recv.is_alive():
            raise RuntimeError("incomplete close")


def observer_flags(cases):
    typing = bool(cases and cases[0] == "--typing-watch")
    watch = typing or bool(cases and cases[0] == "--watch")
    selected = cases[1:] if watch else cases
    mode = ""
    if selected and selected[0] == "--observer":
        if len(selected) < 3 or selected[1] not in (
            "detail",
            "cycle",
            "both",
            "stripe",
        ):
            raise ValueError("expected --observer detail|cycle|both|stripe and a case")
        mode = selected[1]
        selected = selected[2:]
        watch = True
    if not selected or selected[0].startswith("--"):
        raise ValueError("missing case or unexpected observer option")
    return selected, watch, typing, mode


def main(path, host, peer, width, budget, *cases):
    renew = cases[:1] == ("--renew-draft",)
    if renew:
        cases = cases[1:]
    selected, watch, typing_watch, observer = observer_flags(cases)
    dest = Path(path)
    dest.mkdir(parents=True, exist_ok=False)
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        c, addr = s.accept()
        with c:
            if addr[0] != peer:
                raise ValueError("unrecognized peer")
            lab = Lab(Wire(c), dest, int(width), int(budget), watch=watch)
            lab.typing_watch = typing_watch
            lab.renew_draft = renew
            lab.detail = observer in ("detail", "both", "stripe")
            lab.cycle = observer in ("cycle", "both", "stripe")
            lab.stripe = observer == "stripe"
            lab.run(selected)


if __name__ == "__main__":
    main(*sys.argv[1:])
