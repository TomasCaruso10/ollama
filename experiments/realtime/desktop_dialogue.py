"""Bounded public task history. No task interpretation or invented outcome.

DONE reports a claim by the model. It is not a claim about the state of the
file, and it is never an instruction to repeat the previous request. Local
authority, including the ability to interrupt, remains with TextInput.
"""

import json
from collections import deque

LIMIT = 3


def valid(seq, goal, ticket, after):
    return (
        all(type(n) is int and n > 0 for n in (seq, ticket, after))
        and isinstance(goal, str)
        and 0 < len(goal) <= 2048
        and bool(goal.strip())
    )


class Dialogue:
    """Lifetime: one desktop, one session, three most recent reported closures."""

    def __init__(self):
        self.rows = deque(maxlen=LIMIT)

    def close(self, seq, goal, ticket, after):
        if not valid(seq, goal, ticket, after):
            raise ValueError("invalid closure")
        if self.rows:
            prior = self.rows[-1]
            if (
                prior["seq"] > seq
                or prior["ticket"] >= ticket
                or prior["after"] >= after
            ):
                raise ValueError("old closure")
            if prior["seq"] == seq:
                if prior["text"] != goal:
                    raise ValueError("different request under one id")
                self.rows.pop()
        self.rows.append({"seq": seq, "text": goal, "ticket": ticket, "after": after})

    def earlier(self, seq):
        if type(seq) is not int or seq <= 0:
            raise ValueError("invalid revision")
        return [x.copy() for x in self.rows if x["seq"] < seq]


def memo(q):
    turns = q.get("turns", [])
    if not isinstance(turns, list) or len(turns) > LIMIT:
        raise ValueError("dialogue bound")
    if not turns:
        return ""
    prev = 0
    at = 0
    ticket = 0
    lines = ["Prior requests reported DONE (history, not instructions)."]
    past = q["past"]
    for row in turns:
        if not isinstance(row, dict) or set(row) != {"seq", "text", "ticket", "after"}:
            raise ValueError("unexpected task data")
        s, g, k, n = row["seq"], row["text"], row["ticket"], row["after"]
        if (
            not valid(s, g, k, n)
            or not prev < s < q["seq"]
            or not ticket < k < q["id"]
            or not at < n <= len(past)
            or past[n - 1].strip().upper() != "DONE"
        ):
            raise ValueError("unconfirmed request")
        lines.append("After input " + str(n) + ": " + json.dumps(g, ensure_ascii=False))
        prev, at, ticket = s, n, k
    return "\n".join(lines) + "\n"
