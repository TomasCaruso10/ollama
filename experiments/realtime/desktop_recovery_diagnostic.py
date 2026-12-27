"""Offline diagnostic: join locked classifications to their original images."""

import json
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

from desktop_audit import ensure
from desktop_cross_view import measure
from desktop_evidence import src_hash
from desktop_recovery_box_check import encoded
from desktop_recovery_readonly import LABELS, check, locked

STATES = ("SAVE", "CHANGE", "DONE")
MODES = ("N", "O")
DIRECTED = {"Formula": "SAVE", "Traslado": "DONE"}
FILE = "Jarvis-Diagnostico.html"


def summary(table):
    """Count complete paired matches, not just a change of opinion."""
    series = {k: v for k, v in table.items() if k not in DIRECTED}
    ensure(len(series) == 10 and "Marfil" in series, "incomplete cases")
    for case, label in DIRECTED.items():
        ensure(case in table and set(table[case]) == {label}, "directed examples")
    for case, replies in table.items():
        if case in series:
            ensure(set(replies) == set(STATES), "incomplete states")
        ensure(set(replies.values()) <= {*LABELS, "INVALID", "LIMIT"}, "bad label")
    scores = {k: Counter(v[k] for v in series.values()) for k in STATES}
    matches = [k for k, v in series.items() if all(v[s] == s for s in STATES[:2])]
    return {
        "correct": sum(v[k] for k, v in scores.items()),
        "matrix": scores,
        "close_too_early": scores["CHANGE"]["DONE"] + scores["SAVE"]["DONE"],
        "unnecessary_change": scores["DONE"]["CHANGE"] + scores["SAVE"]["CHANGE"],
        "extra_save": scores["DONE"]["SAVE"],
        "pairs": len(matches),
        "pairs_line_only": len(set(matches) - {"Marfil"}),
        "triples": sum(series[k]["DONE"] == "DONE" for k in matches),
        "directed": {k: table[k][v] for k, v in DIRECTED.items()},
    }


def collect(base):
    rows, _ = locked(base)
    result = {}
    scores = {}
    for mode in MODES:
        table, elapsed = check(base, mode)
        scores[mode] = summary(table) | {"median_seconds": round(elapsed, 3)}
        result[mode] = table
    scenes = {}
    files = {}
    for name, label, folder, digest, prompt in rows:
        frames = scenes.setdefault(name, {})
        ensure(label not in frames, "duplicate frame")
        frames[label] = {
            "sha": digest,
            "jpeg": encoded(base / folder, digest),
            "expected": label,
            "prompt": json.loads(prompt),
            "answers": {k: result[k][name][label] for k in MODES},
        }
        files[name, label] = base / folder / (digest + ".jpg")
    output = []
    for name, frames in scenes.items():
        comparison = None
        if name not in DIRECTED:
            ensure(tuple(frames) == STATES, "different frame order")
            ensure(
                frames["SAVE"]["prompt"] == frames["CHANGE"]["prompt"], "different text"
            )
            with (
                Image.open(files[name, "SAVE"]) as a,
                Image.open(files[name, "CHANGE"]) as b,
            ):
                comparison = measure(a, b)
                ensure(a.size == (800, 600), "different desktop")
            # Retrospective description of these images, never used for inference.
            _, top, _, bottom = comparison["box"]
            ensure((448 <= top < bottom <= 464) == (name != "Marfil"), "changed pair")
        output.append(
            {"title": name, "diff": comparison, "frames": list(frames.values())}
        )
    ensure(
        len(output) == 12 and sum(len(c["frames"]) for c in output) == 32, "incomplete"
    )
    return output, scores


def build(base):
    cases, scores = collect(base)
    template = Path(__file__).with_suffix(".html").read_text()
    styles = Path(__file__).with_name("desktop_recovery_box_check.html").read_text()
    css = styles.split("<style>")[1].split("</style>")[0]
    js = template.split("<script>")[1].split("</script>")[0]
    for key, value in (
        ("@CSS@", css),
        ("@SCRIPT@", src_hash(js.encode())),
        ("@SCORES@", json.dumps(scores, ensure_ascii=True)),
        ("@DATA@", json.dumps(cases, ensure_ascii=True)),
    ):
        ensure(template.count(key) == 1, "missing page marker")
        template = template.replace(
            key,
            value.replace("<", "\\u003c") if key in ("@SCORES@", "@DATA@") else value,
        )
    return template.encode(), scores


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data, stats = build(root)
    if sys.argv[2:] == ["export"]:
        with (root / FILE).open("xb") as f:
            f.write(data)
    ensure(data == (root / FILE).read_bytes(), "different diagnostic")
    print(json.dumps(stats, ensure_ascii=False))
