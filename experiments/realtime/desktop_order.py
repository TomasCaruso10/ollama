"""Disambiguate visual order from position. Run on saved editor JPEGs only.

After the first generated chunk the session owner revises the observation,
twice, without sending another instruction. No target, label or key reaches
the client. Trials are scored after completion on the desktop holder.
"""

import json
import random
import statistics
import sys
from contextlib import closing

from bench import OUT, ask, power, server
from desktop_reactive import turn_payload
from desktop_retention import SIZE, digest, insist, samples
from desktop_revision import run_one
from desktop_scorecard import fingerprint
from desktop_session import VisualSession
from direct import runnerport

ASK = (
    "La nota izquierda muestra dos códigos de cuatro cifras uno después del otro y luego LISTO. "
    "Cuando veas LISTO, escribí en la nota derecha los dos códigos concatenados, "
    "en el orden en que aparecieron. Son ocho cifras sin espacios. Mientras tanto esperá."
)


def design(data):
    samples(data, 0, ["without"], 100)
    starts = data["starts"]
    insist(len(starts) % 2 == 0 and len(starts) > 0, "incomplete screen pairs")
    seq = []
    for n in range(0, len(starts), 2):
        pair = starts[n : n + 2]
        for d in range(3):
            for codes in (pair, pair[::-1]):
                seq.append((n // 2, codes + [data["ready"]], d))
    random.Random(28693).shuffle(seq)
    return seq


def metadata(batch, effort):
    insist(effort in ("low", "minimal"), "effort")
    source = (OUT / (batch + ".input.json")).read_bytes()
    data = json.loads(source)
    seq = design(data)
    prompt = turn_payload({"size": SIZE, "goal": ASK, "past": []}, effort)
    return data, seq, prompt, [digest(source), fingerprint(seq), fingerprint(prompt)]


def run(tag, binary, batch, effort):
    insist("AC Power" in power(), "power")
    data, seq, prompt, checks = metadata(batch, effort)
    with (
        server(binary, tag, 32 << 20) as api,
        (OUT / (tag + ".jsonl")).open("x") as out,
    ):
        ask(api, json.loads((OUT / "frames.json").read_text())[32:36])
        with closing(
            VisualSession(runnerport(tag), endpoint="converse", timeout=90)
        ) as link:
            for n, trial in enumerate(seq):
                if n and not n % 8:
                    insist("AC Power" in power(), "power")
                body = prompt.copy()
                if trial[2]:
                    body["changes"] = trial[2]
                r = run_one(link, data, n, trial, native_query=body)
                r.update(identity=checks, binary=binary)
                print(json.dumps(r), file=out, flush=True)
    print(tag, len(seq))


def trace(r, index, trial, identity):
    pair, views, depth = trial
    start = 4 * index + 1
    insist(
        (r["job"], r["views"], r["mode"], r["identity"], r["initial"])
        == (pair, views, depth, identity, start),
        "design changed",
    )
    count = 1 + len(r["shifts"])
    insist(
        0 < count <= 3
        and r["receipt"] == {str(start + i): views[i] for i in range(count)},
        "bad receipts",
    )
    clocks = []
    seen = {}
    rejected = []
    leaves = []
    opened = {}
    done = set()
    for t, e, i, s, kept, claimed in r["trace"]:
        insist(
            start <= i < start + count
            and (not clocks or clocks[-1] <= t)
            and t >= 0
            and kept is None
            and claimed is None,
            "wrong trace",
        )
        clocks.append(t)
        if e == "observed":
            insist(i not in seen, "repeat receipt")
            seen[i] = t
        elif e == "accepted":
            insist(
                i in seen and i not in opened and (i == start or i - 1 in done),
                "admission before retirement",
            )
            opened[i] = 0
        elif e == "conflict":
            insist(
                r["race"] and i - 1 in leaves and i not in opened and i in seen,
                "invalid race",
            )
            rejected.append(i)
        else:
            insist(i in opened and i not in done, "invalid event")
            if e in ("step", "result"):
                insist(s == opened[i] and s < 40, "step mismatch")
                opened[i] += 1
                if e == "result":
                    leaves.append(i)
                    done.add(i)
            else:
                insist(
                    e == "discard" and i + 1 in seen and opened[i] > 0,
                    "no in-flight generation",
                )
                done.add(i)
    insist(
        set(seen) == set(range(start, start + count))
        and done == set(opened) == set(r["closed"])
        and leaves == [r["final"]]
        and bool(rejected) == r["race"]
        and clocks[-1] == r["total"],
        "unfinished",
    )
    for j, t in enumerate(r["shifts"]):
        first = next(u for u, e, k, *_ in r["trace"] if k == start + j and e == "step")
        insist(first <= t <= seen[start + j + 1], "timing")
    idx = r["final"]
    last = list(range(max(start, idx - depth), idx))
    insist(
        last == r.get("changes", []) and (not depth or "changes" in r), "wrong evidence"
    )
    success = not rejected and idx == start + 2 and count == 3
    finish = r["finish"]
    insist(
        (finish, r["reason"]) in (("eos", "stop"), ("length", "length")),
        "unknown boundary",
    )
    return [
        index,
        success,
        len(done) - 1,
        len(last),
        finish,
        r["text"],
        round(1000 * r["total"]),
        round(1000 * (r["total"] - (r["shifts"] or [0])[-1])),
        r["cached"],
        r["tokens"],
    ]


def emit(tag, batch, effort):
    _, seq, _, identity = metadata(batch, effort)
    raw = (OUT / (tag + ".jsonl")).read_bytes()
    rows = [json.loads(x) for x in raw.splitlines()]
    insist(len(rows) == len(seq) and len({r["binary"] for r in rows}) == 1, "mixed")
    report = {
        "tag": tag,
        "binary": rows[0]["binary"],
        "identity": identity,
        "trial": digest(raw),
        "metrics": [
            trace(r, n, q, identity)
            for n, (r, q) in enumerate(zip(rows, seq, strict=True))
        ],
    }
    print(
        json.dumps(
            {"summary": report, "check": fingerprint(report)}, separators=(",", ":")
        )
    )


def evaluate(seq, labels, metrics):
    result = {d: [] for d in range(3)}
    for i, ((pair, keys, depth), m) in enumerate(zip(seq, metrics, strict=True)):
        n, ready, cancel, earlier, finish, reply, total, last, cached, tokens = m
        insist(
            n == i
            and 0 <= last <= total
            and 0 <= cached <= tokens
            and (not ready or (earlier == depth and cancel == 2)),
            "row",
        )
        a, b = [labels[k] for k in keys[:2]]
        right = bool(ready and finish == "eos" and reply == "TYPE " + a + b)
        reverse = bool(ready and finish == "eos" and reply == "TYPE " + b + a)
        result[depth].append(
            {
                "pair": pair,
                "values": [a, b],
                "ready": ready,
                "correct": right,
                "reversed": reverse,
                "cancelled": cancel,
                "reply": reply,
                "time": total,
                "tail": last,
                "finish": finish,
            }
        )
    return result


def score(tag, batch, effort):
    data, seq, _, identity = metadata(batch, effort)
    root = OUT / "xmas" / batch
    key = json.loads((root / "key.json").read_text())
    for i, sha in enumerate(data["starts"]):
        insist(
            (root / f"shot{i:02}/home/Referencia.txt").read_text().strip()
            == key["labels"][sha],
            "label mismatch",
        )
    receipt = json.load(sys.stdin)
    pack = receipt["summary"]
    insist(
        receipt["check"] == fingerprint(pack)
        and pack["identity"] == identity
        and pack["tag"] == tag,
        "wrong receipt",
    )
    answers = evaluate(seq, key["labels"], pack["metrics"])
    for depth, rows in answers.items():
        pairs = {p["pair"] for p in rows}
        both = sum(
            sum(r["correct"] for r in rows if r["pair"] == p) == 2 for p in pairs
        )
        print(
            tag,
            depth,
            len(rows),
            {
                k: sum(r[k] for r in rows)
                for k in ("ready", "correct", "reversed", "cancelled")
            },
            "both",
            both,
            "last_ms",
            statistics.median(r["tail"] for r in rows),
        )
    dest = OUT / "xmas" / (tag + ".order.json")
    doc = json.dumps({"receipt": receipt, "answers": answers}, indent=2)
    if dest.exists():
        insist(doc == dest.read_text(), "incompatible report")
    else:
        with dest.open("x") as f:
            f.write(doc)


if __name__ == "__main__":
    {"run": run, "score": score, "emit": emit}[sys.argv[1]](*sys.argv[2:])
