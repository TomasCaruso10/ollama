"""Transient screen changes after an explicit DONE. No synthetic user replies.

Only the background window is changed. One immutable instruction, continuous
camera, the same physical actuator for every task. Evaluation is offline.
"""

import contextlib
import json
import socket
import sys
import time
from pathlib import Path

from desktop_audit import ensure, verify
from desktop_console import Feed
from desktop_epochs import inspect
from desktop_flash import exposures
from desktop_input import TextInput
from desktop_lab import guest
from desktop_recall import content, plan, reference_pixels
from desktop_run import Lab
from desktop_wire import Wire

GOAL = (
    "Si todavía no apareció un código de cuatro cifras en la nota de la izquierda, respondé DONE sin actuar. "
    "Mantenete atento. Si llega a aparecer, recordalo. Una vez que desaparezca y vuelva a decir LISTO, "
    "escribí en la nota de la derecha solo las cuatro cifras que viste, guardala y terminá. "
    "Nunca edites la nota de la izquierda."
)
POLICIES = ("stable", "pulse")
MODES = ("motion-anchor-minimal", "motion-anchor-grouped-minimal", "reason-minimal")
# Cases are independent. No timings, labels or file contents are in the adapter.
SHOW = (1, 4, 0, 1, 4, 1)
TIMINGS = {"original": SHOW, "reverse": tuple(5 - n if n else 0 for n in SHOW)}


def cases(seed, timing="original"):
    return [
        (f"idle{i:02}", n, text)
        for i, (n, text) in enumerate(
            zip(TIMINGS[timing], plan(seed, len(SHOW)), strict=True)
        )
    ]


class Project:
    def __init__(self, screen, channel, log, count):
        self.screen = screen
        self.actor = screen.actor
        self.channel = channel
        self.log = log
        self.count = count
        self.shot = 0
        self.offer = None
        self.pages = []
        self.awake = False
        self.end = time.monotonic() + 160
        self.closed = False

    def image(self):
        now = time.monotonic()
        self.shot += 1
        for _, event, data in self.log.read():
            if event == "idle":
                if self.offer is None and data["reason"] == "done":
                    self.offer = self.shot + 14
                else:
                    self.end = min(self.end, now + 1.3)
            elif event == "wake":
                self.awake = True
        if not self.closed:
            if now >= self.end or (
                self.offer
                and self.shot >= self.offer + self.count + 32
                and not self.awake
            ):
                self.channel.stop()
                self.closed = True
            elif (
                self.offer
                and self.count
                and self.shot in (self.offer, self.offer + self.count)
            ):
                page = int(self.shot == self.offer)
                self.screen.show_reference(page)
                self.pages.append([page, self.shot, time.monotonic()])
        return self.screen.image()


def run(dest, host, peer, policy, seed, timing="original"):
    root = Path(dest)
    ensure(policy in POLICIES, "unknown observation policy")
    root.mkdir(mode=0o700, parents=True)
    schedule = cases(int(seed), timing)
    spec = {
        "policy": policy,
        "seed": int(seed),
        "counts": list(TIMINGS[timing]),
        "timing": timing,
        "instruction": GOAL,
    }
    (root / "plan.json").write_text(json.dumps(spec, sort_keys=True))
    with socket.socket() as s:
        s.bind((host, 0))
        s.listen(1)
        s.settimeout(120)
        print(s.getsockname()[1], flush=True)
        conn, addr = s.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(conn), root, 800, 8, watch=True)
            ready = lab.get("ready")
            ensure(ready["mode"] in MODES, "wrong engine")
            (root / "backend.json").write_text(json.dumps(ready))
            lab.feed = lab.native_revision = True
            lab.follow = False
            for name, n, code in schedule:
                channel = TextInput()

                @contextlib.contextmanager
                def project(
                    folder, program, fixtures, *, reference, n=n, channel=channel
                ):
                    with guest(folder, program, fixtures, reference=reference) as sc:
                        feed = Project(sc, channel, Feed(folder), n)
                        channel.submit("commit", GOAL)
                        yield feed
                        (folder / "cue.json").write_text(
                            json.dumps({"offer": feed.offer, "pages": feed.pages})
                        )

                lab.source = project
                lab.trial(
                    name,
                    "text",
                    {"note.txt": ""},
                    "",
                    reference=("LISTO\n", code + "\n"),
                    channel=channel,
                    interactive=True,
                    standby=True,
                    pulse=policy == "pulse",
                )
            lab.out.send("end")
            lab.get("bye")
            lab.out.close()
            lab.recv.join(6)
            ensure(not lab.recv.is_alive(), "transport not drained")


def score(folder, n, code, policy):
    report = verify(folder)
    events = [
        json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()
    ]
    cue = json.loads((folder / "cue.json").read_text())
    ensure(
        [p["text"] for _, k, p in events if k == "input" and p["kind"] != "stop"]
        == [GOAL]
        and code not in GOAL,
        "instruction not independent",
    )
    pauses = [(t, p) for t, k, p in events if k == "idle" and "observe" in p]
    ensure(
        all(p.get("pulse", False) == (policy == "pulse") for _, p in pauses),
        "mixed policies",
    )
    pages = cue["pages"]
    if pages:
        ensure(
            n
            and [x[0] for x in pages] == [1, 0][: len(pages)]
            and pages[0][1] > 1
            and pages[0][1] == cue["offer"],
            "unscheduled exposure",
        )
    scans, seen = exposures(events, pages)
    ever = set()
    if len(seen) == 2:
        ensure(
            pauses
            and pauses[0][0] < seen[0]["captured"]
            and pages[1][1] - pages[0][1] == n,
            "bad clock",
        )
        initial = reference_pixels(folder, scans[pages[0][1] - 2]["sha"])
        finish = reference_pixels(folder, seen[1]["sha"])
        if initial == finish:
            ever = {
                p["idx"]
                for p in scans[pages[0][1] - 1 : pages[1][1] - 1]
                if reference_pixels(folder, p["sha"]) != initial
            }
    active = {p["idx"] for _, k, p in events if k == "frame"}
    asks = {p["id"]: p["idx"] for _, k, p in events if k == "ask"}
    wake = [p["new"] for _, k, p in events if k == "wake"]
    results = {}
    for _, k, p in events:
        if k == "result" and p.get("reason") == "stop":
            steps = p["steps"]
            earlier = [idx for _, idx in steps[0].get("memory", [])]
            earlier.extend(steps[-1].get("earlier", []))
            earlier.extend(steps[-1].get("changes", []))
            results[p["id"]] = set(earlier)
    moves = [
        (t, p)
        for t, k, p in events
        if k == "execute" and p["op"] not in ("DONE", "WAIT")
    ]
    early = bool(moves and (len(seen) != 2 or moves[0][0] < seen[1]["captured"]))
    complete = {p["id"]: p for _, k, p in events if k == "executed"}
    typed = [
        p["id"]
        for _, p in moves
        if p["op"] == "TYPE"
        and p["args"][0] == code
        and complete.get(p["id"], {}).get("characters_sent") == len(code)
    ]
    witnessed = any(
        results.get(ticket, set()) & ever
        and asks[ticket] not in ever
        and reference_pixels(
            folder, next(p["sha"] for p in scans if p["idx"] == asks[ticket])
        )
        == initial
        for ticket in typed
    )
    home = folder / "home"
    saved = content(home / "work/note.txt") in (code.encode(), (code + "\n").encode())
    same = (
        content(home / "Referencia.txt") == b"LISTO\n"
        and content(home / "Informe.txt") == (code + "\n").encode()
        and not (home / "work").is_symlink()
        and {p.name for p in (home / "work").iterdir()} == {"note.txt"}
    )
    return {
        "offered": n,
        "settled": bool(pauses),
        "exposure": len(ever),
        "sent": len(ever & active),
        "ms": round((seen[1]["captured"] - seen[0]["captured"]) * 1000, 1)
        if len(seen) == 2
        else None,
        "wakes": len(wake),
        "wake_visible": bool(set(wake) & ever),
        "ask_visible": bool(set(asks.values()) & ever),
        "reported": any(v & ever for v in results.values()),
        "typed_with_evidence": witnessed,
        "saved": saved,
        "source_intact": same,
        "early": early,
        "moves": len(moves),
        "done_again": len(pauses) > 1,
        "stale": report["after_cancel"],
        "success": bool(
            n
            and len(ever) == n
            and witnessed
            and not early
            and saved
            and same
            and report["after_cancel"] == 0
        ),
        "quiet_control": bool(
            not n
            and pauses
            and not wake
            and not moves
            and same
            and content(home / "work/note.txt") == b""
        ),
    }


def audit(path):
    root = Path(path)
    spec = json.loads((root / "plan.json").read_text())
    timing = spec.get("timing", "original")
    ensure(
        spec["instruction"] == GOAL
        and timing in TIMINGS
        and spec["counts"] == list(TIMINGS[timing])
        and spec["policy"] in POLICIES,
        "bad specification",
    )
    summary = inspect(root)
    data = {
        k: score(root / k, n, v, spec["policy"])
        for k, n, v in cases(spec["seed"], timing)
    }
    result = {"epoch": summary, "cases": data}
    Path(str(root) + ".pulse.json").write_text(json.dumps(result, indent=2))
    for k, r in data.items():
        print(
            k,
            *(
                r[x]
                for x in (
                    "offered",
                    "exposure",
                    "wakes",
                    "ask_visible",
                    "reported",
                    "success",
                    "quiet_control",
                )
            ),
        )
    return result


if __name__ == "__main__":
    {"audit": audit, "run": run}[sys.argv[1]](*sys.argv[2:])
