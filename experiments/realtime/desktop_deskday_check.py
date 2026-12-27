"""Offline desk-day evidence: ordinal checkpoints, integrity and saved state.

This evaluator never enters an agent connection. Files are read only on
closed guests. Inspect numeric results in the original pixels at each
checkpoint. A typed expression, a finished action or DONE is not a score.
"""

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from desktop_audit import ensure, verify
from desktop_conversation import drafts
from desktop_deskday import design, seal
from desktop_epochs import inspect
from desktop_recall import content

# Expected outcomes are deliberately outside fixture and runtime modules.
LABELS = {
    "morning": ("94", "61", "Loma", "mayo.txt"),
    "evening": ("38", "57", "Oeste", "plaza.txt"),
    "garden": ("73", "57", "Iris", "tallo.txt"),
    "storm": ("47", "74", "Nube", "rocio.txt"),
    "coast": ("85", "39", "Arena", "faro.txt"),
}
FROZEN = {
    "morning": "5535b38637fa92c6f68033387678828a0a88e41392434ec6fee5cf71c2ff1099",
    "evening": "f463d503a6907e4268cdd68ccf72d4d2e18d05bd38d96393e4ab59fa2b06315d",
    "garden": "ca736ade0112de3bc8b8d153cf76a2eb903249bf8066fd5aad2dd5f8dad9fe30",
    "storm": "5b173d8f5be18675809a0d13657af098872a83d2135a93aba428ddf8be47f688",
    "coast": "a1f592836911b98ac70dfe4e706293ee33bfd5ad469fac4244d27dbfba0e7f20",
}


def desk_state(home, series):
    first, _, target, renamed = LABELS[series]
    root = home / "work"
    ensure(
        not home.is_symlink() and root.is_dir() and not root.is_symlink(),
        "invalid guest",
    )
    paths = list(root.iterdir())
    ensure(not any(p.is_symlink() for p in paths), "unexpected symlink")
    saved = content(home / "Referencia.txt") in (
        first.encode(),
        (first + "\n").encode(),
    )
    folder = (root / target).is_dir() and not any((root / target).iterdir())
    correct = content(root / renamed) == b"Archivo de prueba\n" and not any(
        (root / name).exists() for name in design(series)["files"]
    )
    return {
        "copy_saved": saved,
        "created_empty": folder,
        "renamed_preserved": correct,
        "exact_files": {q.name for q in paths} == {target, renamed}
        and folder
        and correct,
        "listing": sorted(q.name for q in paths),
    }


def trace(rows, plan):
    actual = [(p["kind"], p["text"]) for _, k, p in rows if k == "input"]
    expected = []
    for line, _, _ in plan["lines"]:
        expected.extend([("draft", s) for s, _ in drafts(line)] + [("commit", line)])
    ensure(
        actual and actual == [*expected, ("stop", "")][: len(actual)],
        "altered instructions",
    )
    committed = [
        (i, p["seq"], p["received"])
        for i, (_, k, p) in enumerate(rows)
        if k == "input" and p["kind"] == "commit"
    ]
    tasks = []
    for ordinal, (i, seq, at) in enumerate(committed, 1):
        ensure(seq == 4 * ordinal, "unaccounted input")
        j = next(
            (k for k in range(i + 1, len(rows)) if rows[k][1] == "input"), len(rows)
        )
        span = rows[i:j]
        asks = [p["id"] for _, k, p in span if k == "ask"]
        records = [p for _, k, p in span if k == "executed" and p["id"] in asks]
        acts = [e for e in records if e["first_press"] is not None]
        pauses = [p["reason"] for _, k, p in span if k == "idle"]
        frames = [p for _, k, p in span if k in ("frame", "local_frame")]
        sample = frames[-1] if frames else None
        tasks.append(
            {
                "seq": seq,
                "close": pauses[-1] if pauses else None,
                "queries": len(asks),
                "physical": sum(p["physical_events"] for p in records),
                "started": any(k == "first" and p["id"] in asks for _, k, p in span),
                "first_press_ms": round((acts[0]["first_press"] - at) * 1000, 1)
                if acts
                else None,
                "checkpoint": None
                if not sample
                else [sample["idx"], sample["sha"], sample["captured"]],
                "seconds": round(span[-1][0] - at, 3),
            }
        )
    return tasks


def summarize(folder, plan):
    validated = verify(folder)
    rows = [json.loads(l) for l in (folder / "events.jsonl").read_text().splitlines()]
    stimuli = json.loads((folder / "stimulus.json").read_text())
    tasks = trace(rows, plan)
    ensure(
        len(stimuli) <= len(tasks)
        and all(
            i == r[1] and r[0] == tasks[i]["seq"] and r[2] == plan["lines"][i][1]
            for i, r in enumerate(stimuli)
        ),
        "misaligned messages",
    )
    first_ids = {p["id"] for _, k, p in rows if k == "ask" and p["seq"] == 4}
    started = bool(tasks and tasks[0]["started"])
    revoked = {p["id"] for _, k, p in rows if k == "revision" and p["reason"] == "text"}
    first_sent = any(
        k in ("executed", "interrupted")
        and p["id"] in first_ids
        and p["physical_events"]
        for _, k, p in rows
    )
    out = {
        "received": len(tasks),
        "signals": stimuli,
        "checkpoints": tasks,
        "operator_replaced": bool(
            stimuli
            and stimuli[0][3] == "token"
            and started
            and first_ids & revoked
            and not first_sent
        ),
        "physical_before_revision": first_sent,
        "frames": validated["frames"],
        "stale": validated["after_cancel"],
        "revoked": validated["cancelled"],
        "shifts": validated["scene_revisions"],
        "files": desk_state(folder / "home", plan["series"]),
    }
    return out


def proof(path, key):
    ensure(
        isinstance(key, str)
        and len(key) == 64
        and all(k in "0123456789abcdef" for k in key),
        "malformed id",
    )
    source = path / (key + ".jpg")
    ensure(
        not source.is_symlink()
        and source.is_file()
        and hashlib.sha256(source.read_bytes()).hexdigest() == key,
        "changed pixels",
    )
    with Image.open(source) as pic:
        ensure(pic.size == (800, 600), "unexpected resolution")
        return pic.convert("RGB")


def audit(path):
    root = Path(path)
    spec = json.loads((root / "design.json").read_text())
    series = spec["plan"]["series"]
    ensure(
        FROZEN[series] == seal(series)
        and spec["plan"] == design(series)
        and sorted(spec["order"]) == ["left", "right"],
        "changed plan",
    )
    summary = {
        "epochs": inspect(root),
        "series": series,
        "expected_calc": LABELS[series][:2],
        "sides": {},
    }
    canvas = Image.new("RGB", (960, 5 * 388), (15, 22, 32))
    draw = ImageDraw.Draw(canvas)
    for column, name in enumerate(("workleft", "workright")):
        folder = root / name
        claimed = spec.get("pointer", False)
        ensure(type(claimed) is bool, "unknown environment")
        for line in (folder / "events.jsonl").read_text().splitlines():
            _, event, data = json.loads(line)
            if event in ("ask", "reserve"):
                ensure(
                    data.get("focus") == ("pointer" if claimed else None),
                    "mismatched keyboard routing",
                )
        out = summarize(folder, spec["plan"])
        summary["sides"][name] = out
        print(
            name,
            out["operator_replaced"],
            out["received"],
            out["files"],
            [r["close"] for r in out["checkpoints"]],
        )
        for row, r in enumerate(out["checkpoints"][1:]):
            label = f"{name}   {row + 1}/5   {r['close']}   {r['seconds']:.2f} s"
            draw.text((480 * column + 10, 388 * row + 4), label, fill="white")
            if r["checkpoint"]:
                pic = proof(folder, r["checkpoint"][1])
                canvas.paste(pic.resize((480, 360)), (column * 480, row * 388 + 24))
    canvas.save(Path(str(root) + ".checkpoints.png"))
    Path(str(root) + ".deskday.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    audit(sys.argv[1])
