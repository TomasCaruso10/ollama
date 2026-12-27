"""Repeat an existing two-window task with different notes, no operator inputs."""

import sys
from contextlib import contextmanager

import desktop_recovery_transfer as lab
from desktop_recovery_second import CASES

NAMES = (
    "sur67.txt",
    "mar28.txt",
    "sol53.txt",
    "sur96.txt",
    "sur60.txt",
    "luz17.txt",
    "pan42.txt",
    "sur68.txt",
)
JOBS = tuple("name" + k for k in "ABCDEFGH")


@contextmanager
def names():
    records, pairs = lab.CASES, lab.PAIRS
    app, files, goal, note = CASES["job06"]
    if app != "files" or note != "sur66.txt\n" or len(set(NAMES)) != 8:
        raise ValueError("different source task")
    data = {
        key: (app, files.copy(), lab.FOCUS + goal, filename + "\n")
        for key, filename in zip(JOBS, NAMES, strict=True)
    }
    try:
        lab.CASES = data
        lab.PAIRS = tuple(JOBS[i : i + 2] for i in range(0, len(JOBS), 2))
        yield
    finally:
        lab.CASES, lab.PAIRS = records, pairs


def designs():
    with names():
        return [lab.plan(n) for n in range(1, 5)]


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        with names():
            print(lab.freeze())
    elif len(sys.argv) == 7 and sys.argv[1] == "run":
        with names():
            lab.run(*sys.argv[2:])
    else:
        sys.exit("freeze | run PATH HOST PEER PAIR MODE")
