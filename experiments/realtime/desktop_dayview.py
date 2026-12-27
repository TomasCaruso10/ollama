"""Two post-hoc desktop timelines. Build only after both sandboxes have closed.

The only human inputs are the two observed calculator display readings
per side. A separate manifest pins those readings to the selected originals.
No network, user state, commands to the engine or hidden tokens are exported.
"""

import hashlib
import itertools
import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_deskday import design, seal
from desktop_deskday_check import FROZEN, LABELS, summarize
from desktop_epochs import inspect
from desktop_evidence import capture, compact, src_hash
from desktop_recall import content

SIDES = ("workright", "workleft")
TITLES = (
    "Corregir",
    "Calcular",
    "Copiar y guardar",
    "Volver a calcular",
    "Crear carpeta",
    "Renombrar",
)


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grades(report, expectation, visible):
    wanted, other, _, _ = expectation
    files = report["files"]
    return [
        report["operator_replaced"] and not report["physical_before_revision"],
        visible[0] == wanted,
        visible[0] == wanted and files["copy_saved"],
        visible[1] == other,
        files["created_empty"],
        files["renamed_preserved"],
    ]


def parts(events, frames, checks, lines):
    timeline = {f[1]: f[0] for f in frames}
    ensure(
        len(timeline) == len(frames)
        and all(a[0] < b[0] for a, b in itertools.pairwise(frames)),
        "unordered capture clock",
    )
    inputs = [(t, p) for t, k, p in events if k == "input"]
    ensure(
        len(inputs) == 25 and inputs[-1][1]["kind"] == "stop" and len(checks) == 6,
        "incomplete input trace",
    )
    pieces = []
    for i, (text, _, _) in enumerate(lines):
        group = inputs[4 * i : 4 * i + 4]
        ensure(
            [p["kind"] for _, p in group] == ["draft"] * 3 + ["commit"]
            and group[-1][1]["text"] == text,
            "mismatched operator timeline",
        )
        start = group[0][0] if i else 0
        end = inputs[4 * i + 4][0]
        check = checks[i]
        idx, sha, _ = check["checkpoint"]
        # "L7" is a local camera row, not an inferior/superior wire number.
        # Use the recorded capture order for both domains.
        ensure(idx in timeline, "unknown checkpoint")
        recent = [f for f in frames if start <= f[0] < end and f[0] <= timeline[idx]]
        ensure(recent and recent[-1][1:] == [idx, sha], "no verified final frame")
        action = [
            t
            for t, k, p in events
            if k == "execute" and start <= t < end and p["op"] not in ("WAIT", "DONE")
        ]
        first = next(
            (t for t, k, p in events if k == "first" and start <= t < end), None
        )
        pieces.append(
            {
                "title": TITLES[i],
                "start": start,
                "at": group[-1][0],
                "end": end,
                "first": first,
                "physical": check["physical"],
                "actions": action,
                "reason": check["close"],
                "last": idx,
                "checkpoint_ms": timeline[idx],
                "sha": sha,
                "text": text,
            }
        )
    return pieces


def observe(path, series, *readings):
    r = Path(path)
    ensure(
        len(readings) == 4 and all(v == "_" or v.isdecimal() for v in readings),
        "two display readings per side; _ for empty",
    )
    spec = {"series": series, "session": r.name, "sides": {}}
    for i, name in enumerate(SIDES):
        obs = [None if v == "_" else v for v in readings[2 * i : 2 * i + 2]]
        spec["sides"][name] = {
            "calculator": obs,
            "sha256": fingerprint(r / name / "events.jsonl"),
        }
    with Path(str(r) + ".readings.json").open("x") as f:
        json.dump(spec, f, indent=2, sort_keys=True)


def dataset(root):
    manifest = json.loads(Path(str(root) + ".readings.json").read_text())
    ensure(
        root.name == manifest["session"] and set(manifest["sides"]) == set(SIDES),
        "source session",
    )
    series = manifest["series"]
    spec = json.loads((root / "design.json").read_text())
    plan = design(series)
    ensure(
        seal(series) == FROZEN[series]
        and spec["plan"] == plan
        and sorted(spec["order"]) == ["left", "right"],
        "stimulus changed",
    )
    inspect(root)
    pool = {}
    runs = []
    for side in SIDES:
        folder = root / side
        m = manifest["sides"][side]
        ensure(
            fingerprint(folder / "events.jsonl") == m["sha256"],
            "readings no longer match observations",
        )
        report = summarize(folder, plan)
        ensure(
            report["received"] == 6 and report["stale"] == 0,
            "incomplete or revoked actions",
        )
        calc = m["calculator"]
        checks = grades(report, LABELS[series], calc)
        row = {
            "title": side,
            "why": "",
            "status": "ok" if all(checks[1:]) else "partial",
            "path": str(root.name + "/" + side),
        }
        record = capture(root.parent, row, pool)
        sections = parts(
            record["events"], record["frames"], report["checkpoints"], plan["lines"]
        )
        note = content(folder / "home/Referencia.txt")
        ensure(note is not None and len(note) <= 128, "unexpected saved data")
        runs.append(
            {
                "side": side,
                "display": calc,
                "note": note.decode("utf-8").strip(),
                "files": report["files"]["listing"],
                "checks": checks,
                "sections": sections,
                "events": record["events"],
                "frames": record["frames"],
                "duration": record["duration"],
                "sha": record["fingerprint"],
                "mode": record["mode"],
                "model": record["model"],
                "queries": record["queries"],
                "local": record["local"],
            }
        )
    ensure(
        runs[0]["mode"] == runs[1]["mode"] and runs[0]["model"] == runs[1]["model"],
        "different adapters",
    )
    return {
        "pool": compact(pool),
        "runs": runs,
        "target": LABELS[series],
        "source": root.name,
    }


def build(root, dest):
    data = dataset(Path(root))
    raw = (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    template = Path(__file__).with_name("desktop_dayview.html").read_text()
    digest = src_hash(
        template.split("<script>", 1)[1].split("</script>", 1)[0].encode()
    )
    with Path(dest).open("x") as f:
        f.write(template.replace("@SCRIPT@", digest).replace("@DATA@", raw))
    print(
        len(data["pool"]),
        [(len(r["frames"]), sum(r["checks"][1:])) for r in data["runs"]],
        fingerprint(Path(dest)),
    )


if __name__ == "__main__":
    {"observe": observe, "build": build}[sys.argv[1]](*sys.argv[2:])
