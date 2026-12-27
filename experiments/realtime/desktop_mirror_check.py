"""Counterbalanced repositioning of the three windows, never a planning input."""

import json
import sys
from pathlib import Path

from PIL import Image

from desktop_audit import ensure
from desktop_brief import spec
from desktop_brief_check import audit
from desktop_contract_check import DEVICE, LOCK, WRAPPED, add, freeze
from desktop_scene import delta

PAIRS = {
    "A": ("marea", WRAPPED),
    "B": ("marea", DEVICE),
    "C": ("playa", DEVICE),
    "D": ("playa", WRAPPED),
}
OTHER = {"left": "right", "right": "left"}


def unchanged(name):
    initial = spec(name)
    mirrored = spec("espejo" + name)
    ensure(mirrored["series"] == "espejo" + initial["series"], "wrong series")
    ensure(
        {
            **mirrored,
            "series": initial["series"],
            "order": initial["order"],
            "fixtures": initial["fixtures"],
        }
        == initial,
        "other changes",
    )
    ensure([OTHER[s] for s in initial["order"]] == mirrored["order"], "order changed")
    ensure(
        all(
            initial["fixtures"][k] == mirrored["fixtures"][v] for k, v in OTHER.items()
        ),
        "content changed",
    )


def tiles(image, side):
    ensure(image.size == (800, 600), "bad geometry")
    calc, files = (0, 380) if side == "left" else (420, 0)
    return {
        "calc": image.crop((calc, 0, calc + 380, 600)),
        "files": image.crop((files, 0, files + 420, 380)),
        "text": image.crop((files, 380, files + 420, 600)),
    }


def panel(path, side):
    with Image.open(path / ("brief" + side) / "initial-view.png") as picture:
        return tiles(picture.convert("RGB"), side)


def compare(base, labels="ABCD"):
    base = Path(base)
    ensure(freeze() == LOCK, "prior protocol changed")
    ensure(labels in ("AD", "ABCD"), "required original groups")
    groups = {}
    stats = {}
    for key in labels:
        name, mode = PAIRS[key]
        unchanged(name)
        a, b = [base / (prefix + key) for prefix in ("xmasContract", "xmasMirror")]
        normal = audit(a, name, mode)
        mirror = audit(b, "espejo" + name, mode)
        groups[key] = {"original": normal, "swapped": mirror}
        for side, other in OTHER.items():
            ta, tb = panel(a, side), panel(b, other)
            info = {
                "screen": {k: delta(ta[k], tb[k]) for k in ta},
                "steps": [
                    normal["items"][side]["actions"],
                    mirror["items"][other]["actions"],
                ],
                "done": [
                    normal["items"][side]["closed"],
                    mirror["items"][other]["closed"],
                ],
                "correct": [
                    normal["items"][side]["all"],
                    mirror["items"][other]["all"],
                ],
            }
            stats[key + "-" + side] = info
            print(key, side, info)
    data = {"runs": groups, "pairs": stats, "scores": {}}
    for field in ("original", "swapped"):
        data["scores"][field] = add([s[field] for s in groups.values()])
    for side in OTHER:
        data["scores"][side] = add(
            [
                {"items": {side: v["items"][side]}}
                for s in groups.values()
                for v in s.values()
            ]
        )
    print(data["scores"])
    (base / ("mirror-" + labels + ".json")).write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n"
    )
    return data


if __name__ == "__main__":
    compare(*sys.argv[1:])
