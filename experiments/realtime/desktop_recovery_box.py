"""Hidden-label control: vary one file name in otherwise identical test desktops."""

import hashlib
import json
import sys
from contextlib import contextmanager

import desktop_recovery_transfer as lab

NAMES = ("91-18.txt", "91-19.txt", "93-28.txt", "51+18.txt")
JOBS = tuple(f"job{k}right" for k in "ABCD")


@contextmanager
def boxes():
    """Supply local synthetic documents to the existing evaluation harness."""
    records, pairs = lab.CASES, lab.PAIRS
    app, files, goal, note = records["job10right"]
    if app != "counter" or files != {"Caja": {NAMES[0]: "Pedido\n"}}:
        raise ValueError("reference fixture changed")
    data = {
        tag: (app, {"Caja": {name: "Pedido\n"}}, goal, note)
        for tag, name in zip(JOBS, NAMES, strict=True)
    }
    try:
        lab.CASES, lab.PAIRS = data, (JOBS[:2], JOBS[2:])
        yield
    finally:
        lab.CASES, lab.PAIRS = records, pairs


def designs():
    with boxes():
        return [lab.plan(i) for i in (1, 2)]


def freeze():
    return hashlib.sha256(json.dumps(designs(), sort_keys=True).encode()).hexdigest()


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        print(freeze())
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with boxes():
            lab.run(*sys.argv[2:])
    else:
        sys.exit("freeze | run PATH HOST PEER PAIR MODE")
