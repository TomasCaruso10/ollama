"""One free instruction, synthetic inputs only, on the isolated X11 laboratory."""

import argparse
import ipaddress
import json
import re
import socket
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_epochs import inspect
from desktop_metrics import audit_case
from desktop_run import Lab
from desktop_tandem import pair
from desktop_wire import Wire

MODE = "proof-journal2-anchor-minimal"
READY = {"event": "ready", "backend": "Inkling", "binary": "realtime25", "mode": MODE}
LAYOUTS = {
    "mesa": ("counter", "left"),
    "espejo": ("counter", "right"),
    "calc": ("calc", "left"),
    "files": ("files", "left"),
    "sheet": ("sheet", "left"),
}
NETWORKS = tuple(
    ipaddress.ip_network(n)
    for n in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",
        "127.0.0.0/8",
    )
)
ROOT = Path(__file__).resolve().parents[2] / "build" / "lab" / "practice"


def address(value):
    ip = ipaddress.IPv4Address(value)
    ensure(any(ip in n for n in NETWORKS), "private IPv4 addresses only")
    return str(ip)


def destination(tag):
    ensure(re.fullmatch("[A-Za-z][A-Za-z0-9]{0,39}", tag), "use a new alphanumeric tag")
    ensure(
        not any(
            p.is_symlink() for p in (ROOT, ROOT.parent, ROOT.parent.parent, ROOT / tag)
        ),
        "unexpected symlink",
    )
    return ROOT / tag


def instruction(pairs):
    data = dict(pairs)
    ensure(
        len(pairs) == len(data) == 2 and set(data) == {"goal", "note"},
        "goal and note required once",
    )
    for key in ("goal", "note"):
        s = data[key]
        ensure(
            isinstance(s, str)
            and 0 < len(s.encode()) <= (1024 if key == "goal" else 512)
            and s.strip()
            and all(c.isprintable() or (key == "note" and c == "\n") for c in s)
            and "<|" not in s,
            "use short plain synthetic text",
        )
    return data


def parse(raw):
    ensure(0 < len(raw) <= 8192, "expected one short JSON document")
    data = json.loads(raw, object_pairs_hook=instruction)
    ensure(isinstance(data, dict), "expected a JSON object")
    return data


def fixtures(program):
    if program == "files":
        return {"guia.txt": "Original\n", "Caja": {"hoja.txt": "Ensayo\n"}}
    if program == "counter":
        return {"guia.txt": "Original\n"}
    return {}


def operate(lab, layout, data):
    ready = lab.get("ready")
    ensure(ready == READY, "wrong client or backend")
    program, side = LAYOUTS[layout]
    lab.follow = False
    lab.native_revision = lab.feed = lab.reflect = lab.orient = lab.reread = True
    lab.timeout = 540
    lab.trial(
        "practice" + side,
        program,
        fixtures(program),
        data["goal"],
        reference=data["note"],
        announce_focus=True,
    )
    lab.out.send("end")
    lab.get("bye")
    lab.out.close()
    lab.recv.join(6)
    ensure(not lab.recv.is_alive(), "receiver not closed")
    return ready


def saved_state(home):
    """After guest shutdown only. No symlinks, process files or other directories."""
    ensure(home.is_dir() and not home.is_symlink(), "unsafe home")
    state = {}

    def visit(p, depth):
        ensure(
            not p.is_symlink() and depth <= 12 and len(state) < 256,
            "invalid guest item",
        )
        name = p.relative_to(home).as_posix()
        if p.is_dir():
            state[name] = "directory"
            for child in sorted(p.iterdir()):
                visit(child, depth + 1)
        else:
            ensure(
                p.is_file() and p.stat().st_nlink == 1 and p.stat().st_size <= 4 << 20,
                "unexpected file",
            )
            state[name] = fingerprint(p)

    for child in ("Referencia.txt", "work"):
        p = home / child
        if p.exists() or p.is_symlink():
            visit(p, 0)
        else:
            state[child] = "absent"
    return state


def evaluate(root):
    config = json.loads((root / "session.json").read_text())
    ensure(
        config["client"] == READY == json.loads((root / "backend.json").read_text())
        and inspect(root)["resets"] == 1,
        "wrong session",
    )
    side = LAYOUTS[config["layout"]][1]
    folder = root / ("practice" + side)
    stats = audit_case(folder)
    events = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
    goals = [(v["kind"], v["text"]) for _, k, v in events if k == "input"]
    ensure(
        goals == [("commit", config["data"]["goal"])]
        and all(
            v["goal"] == config["data"]["goal"] and v["focus"] == "pointer"
            for _, k, v in events
            if k == "ask"
        )
        and stats["totals"]["after_cancel"] == 0,
        "different instruction or stale input",
    )
    acted = {v["id"] for _, k, v in events if k == "executed"}
    read = {v["id"] for _, k, v in events if k == "orientation"}
    retired = {v["id"] for _, k, v in events if k == "revision"}
    outputs = [v for _, k, v in events if k == "result" and v["id"] not in retired]
    ensure(
        len(outputs) <= 22
        and len(read) <= 1
        and not read & acted
        and (not acted or read),
        "invalid reading or step count",
    )
    return {
        "session": fingerprint(root / "session.json"),
        "saved": saved_state(folder / "home"),
        "images": {
            n: fingerprint(folder / n) for n in ("initial-view.png", "final-view.png")
        },
        "log": stats["hash"],
        "closed": stats["closed"],
        "decisions": len(outputs),
        "frames": stats["totals"]["sent"],
        "seconds": stats["active_s"],
        "reviews": [p["review"][0] for _, k, p in events if k == "reconsider"],
        "result": "Sin calificar: comprobar pantalla, nota y directorio.",
    }


def run(root, host, peer, layout, data):
    host, peer = address(host), address(peer)
    ensure(layout in LAYOUTS, "unknown synthetic layout")
    root.mkdir(mode=0o700, parents=True)
    with socket.socket() as sock:
        sock.bind((host, 0))
        sock.listen(1)
        sock.settimeout(120)
        print(sock.getsockname()[1], flush=True)
        conn, addr = sock.accept()
        with conn:
            ensure(addr[0] == peer, "unexpected peer")
            lab = Lab(Wire(conn), root, 800, 22, source=pair, watch=True)
            ready = operate(lab, layout, data)
    with (root / "backend.json").open("x") as f:
        json.dump(ready, f, indent=2)
    with (root / "session.json").open("x") as f:
        json.dump(
            {"layout": layout, "client": READY, "data": data},
            f,
            ensure_ascii=False,
            indent=2,
        )
    record = evaluate(root)
    with (root / "receipt.json").open("x") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    command = ap.add_subparsers(dest="command", required=True)
    start = command.add_parser(
        "run", help="new tag; read a synthetic JSON instruction on stdin"
    )
    start.add_argument("tag")
    start.add_argument("host")
    start.add_argument("peer")
    start.add_argument("layout", choices=LAYOUTS)
    check = command.add_parser(
        "check", help="recheck a closed trace, not task correctness"
    )
    check.add_argument("tag")
    args = ap.parse_args()
    root = destination(args.tag)
    if args.command == "run":
        run(root, args.host, args.peer, args.layout, parse(sys.stdin.buffer.read(8193)))
    record = evaluate(root)
    ensure(
        record == json.loads((root / "receipt.json").read_text()), "different evidence"
    )
    print(json.dumps(record, ensure_ascii=False, indent=2))
    print("Evidencia:", root)


if __name__ == "__main__":
    main()
