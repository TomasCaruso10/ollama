"""Postflight for unfamiliar applications. No live route imports this checker."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_dayview import fingerprint
from desktop_documents import design, packet, signature, tasks
from desktop_effort_check import files_are
from desktop_epochs import inspect
from desktop_metrics import audit_case
from desktop_recall import content

LOCK = "09e9a68caf31a9dbcd4a489ae489dc211640a7d8b5c0b3390b34e8da7b623a9b"
ORDER = {"A": "lago", "B": "cerro", "C": "oeste", "D": "norte"}


def original(path, raw):
    if isinstance(raw, str):
        raw = raw.encode()
    return (
        not any(q.is_symlink() for q in [path, path.parent, path.parent.parent])
        and path.is_file()
        and path.stat().st_size == len(raw)
        and path.read_bytes() == raw
    )


def location(work, documents, name, expected):
    intact = all(original(work / k, v) for k, v in documents.items())
    single = files_are(work, [*documents, name])
    match = content(work / name) == expected.encode()
    return {
        "correct": intact and single and match,
        "original": intact,
        "single": single,
        "bytes": match,
    }


def book(work, documents, pages, request, reading):
    correct = [k for k, v in pages if k == request and reading == [k, v]]
    intact = files_are(work, documents) and original(
        work / "Fichas.pdf", documents["Fichas.pdf"]
    )
    return {
        "correct": intact and bool(correct),
        "original": intact,
        "both_visible": bool(correct),
    }


def proof(root):
    return {
        f"{app}/{k}": fingerprint(root / app / k)
        for app in ["booklet", "bundle"]
        for k in ["initial.png", "final.png", "events.jsonl"]
    }


def observe(folder, title, code):
    root = Path(folder)
    ensure(title == "_" or title.isalpha() and len(title) < 20, "title or _")
    ensure(
        code == "_" or code.isascii() and code.isdigit() and len(code) < 12, "code or _"
    )
    with Path(str(root) + ".document.reading.json").open("x") as f:
        json.dump({"hashes": proof(root), "display": [title, code]}, f, indent=2)


def audit(folder):
    path = Path(folder)
    ensure(signature() == LOCK, "document fixtures or prompts changed")
    spec = json.loads((path / "design.json").read_text())
    series = spec["series"]
    ensure(spec == design(series), "altered inputs")
    ready = json.loads((path / "backend.json").read_text())
    ensure(
        ready
        == {
            "backend": "Inkling",
            "event": "ready",
            "mode": spec["mode"],
            "binary": spec["binary"],
        },
        "backend",
    )
    ensure(inspect(path)["resets"] == 2, "partial sessions")
    records = json.loads(Path(str(path) + ".document.reading.json").read_text())
    ensure(records["hashes"] == proof(path), "screenshots changed")
    pages, entries, focus, filename = packet(series)
    summaries = {}
    for app, fixtures, goal in tasks(series):
        p = path / app
        report = audit_case(p)
        seq = [json.loads(l) for l in (p / "events.jsonl").read_text().splitlines()]
        ensure(
            [q["text"] for _, k, q in seq if k == "input"] == [goal],
            "extra instructions",
        )
        jobs = [q for _, k, q in seq if k == "ask"]
        ensure(
            jobs and all(q["seq"] == 1 and q["goal"] == goal for q in jobs),
            "changed prompt",
        )
        work = p / "home" / "work"
        row = (
            book(work, fixtures, pages, focus, records["display"])
            if app == "booklet"
            else location(work, fixtures, filename, entries[filename])
        )
        counts = report["totals"]
        ensure(not counts["after_cancel"], "late execution")
        summaries[app] = row | {
            "closed": report["closed"],
            "actions": counts["nontrivial"],
            "received": counts["sent"],
            "overlap": counts["during"],
            "queries": counts["queries"],
            "time": report["active_s"],
            "hash": report["hash"],
        }
        print(series, app, row, report["closed"])
    result = {"series": series, "results": summaries, "screen": records["display"]}
    Path(str(path) + ".document.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def report(root):
    result = {}
    for key, name in ORDER.items():
        row = audit(Path(root) / ("xmasDoc" + key))
        ensure(row["series"] == name, "out of order")
        result[key] = row
    for k in ("booklet", "bundle"):
        rows = [v["results"][k] for v in result.values()]
        print(
            k,
            {
                m: sum(v[m] for v in rows)
                for m in (
                    "correct",
                    "original",
                    "received",
                    "overlap",
                    "time",
                    "actions",
                    "queries",
                )
            },
            sum(v["closed"] == "done" for v in rows),
        )


if __name__ == "__main__":
    {"observe": observe, "audit": audit, "report": report}[sys.argv[1]](*sys.argv[2:])
