"""Offline manifest for the predeclared two-way switch. No answers go to MLX."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import build
from desktop_recall import audit, content


def manifest(root, prefix):
    listing = []
    grouped = []
    codes = set()
    for seed, baseline, transfer in ((241211, "A", "B"), (241212, "D", "C")):
        arms = []
        for letter, policy in [(transfer, "anchor"), (baseline, "off")]:
            name = prefix + letter
            folder = root / name
            config = json.loads((folder / "backend.json").read_text())
            plan = json.loads((folder / "plan.json").read_text())
            ensure(plan["seed"] == seed, "unknown order")
            ensure(
                (
                    config["first"],
                    config["second"],
                    config["after"],
                    config["resume"],
                    config["carry"],
                )
                == ("mlx", "reference", 1, 2, policy),
                "unexpected swap",
            )
            reports = audit(str(folder))
            ensure(len(reports) == 3, "missing sessions")
            arms.append((folder, reports))
        # Fixed ordinal for first exhibit; include every trial from both arms.
        for i in (1, 0, 2):
            pair = []
            for arm, (folder, records) in enumerate(arms):
                r = records[i]
                name = folder / r["trial"]
                goal = r["code"]
                saved = content(name / "home/work/note.txt")
                ensure(saved is not None and len(saved) < 30, "invalid final file")
                stored = saved.decode("ascii").strip() or "(vacío)"
                ensure(
                    r["sources_intact"]
                    and not r["stale"]
                    and r["only_wait"]
                    and r["stable_source"],
                    "bad trial",
                )
                provider = [
                    json.loads(l)[2]["steps"][-1].get("adapter")
                    for l in (name / "events.jsonl").read_text().splitlines()
                    if json.loads(l)[1] == "result" and json.loads(l)[2].get("steps")
                ]
                ensure(
                    provider[:3] == ["mlx", "reference", "mlx"]
                    and set(provider[2:]) == {"mlx"},
                    "incomplete route",
                )
                code_answer = r["steps"][1]
                ensure(len(code_answer) < 40, "long reply")
                caption = "Sin memoria visual" if arm else "Con memoria visual"
                listing.append(
                    {
                        "chapter": f"Aviso {goal}",
                        "title": f"{goal} · {caption}",
                        "path": str(name.relative_to(root)),
                        "why": f"Inkling vio {goal}. Al desaparecer, MiniCPM-o respondió «{code_answer}». Inkling retomó la tarea. Archivo: {stored}. Cierre: {r['end']}.",
                        "status": "ok" if r["success"] else "fail",
                        "cue": ["result", 2, "Decisión de MiniCPM-o"],
                    }
                )
                pair.append(r)
            a, b = pair
            ensure(a["code"] == b["code"] and a["code"] not in codes, "unpaired code")
            codes.add(a["code"])
            grouped.append(
                {
                    "code": a["code"],
                    "same_jpeg": a["first"] == b["first"] and a["probe"] == b["probe"],
                    "same_area": a["initial_pixels"] == b["initial_pixels"]
                    and a["probe_pixels"] == b["probe_pixels"],
                    "with": [a["first_input_full_code"], a["success"], a["end"]],
                    "without": [b["first_input_full_code"], b["success"], b["end"]],
                }
            )
    return listing, grouped


def package(root, prefix, stem):
    root = Path(root)
    listing, grouped = manifest(root, prefix)
    for suffix, data in [(".manifest.json", listing), (".pairs.json", grouped)]:
        with (root / (stem + suffix)).open("x") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    build(root / (stem + ".manifest.json"), root / (stem + ".html"))
    print(json.dumps(grouped))


if __name__ == "__main__":
    package(*sys.argv[1:])
