"""Mac: compare the same visual prompt via regular and stepwise generation.

No controller, labels or semantic parser. On interruption, discard the local
list of generated IDs and do not send it with a new prompt.
"""

import base64
import hashlib
import http.client
import json
import random
import sys

from bench import OUT, ask, clock, power, server
from direct import generate, request, runnerport
from incremental import eval_request, incremental

LIMIT = 10

# The answer header is explicitly opened by the request. Finish at its
# first protocol boundary, not at the end of an entire multi-message sample.
# See model/parsers/inkling2.go. Never fix, trim or translate the content.
BOUNDARIES = ("<|end_message|>", "<|content_model_end_sampling|>")


def message_text(raw):
    end = min((raw.index(tag) for tag in BOUNDARIES if tag in raw), default=None)
    return raw[:end] if end is not None else None


def generate_ids(forward, payload, limit, current=lambda: True):
    previous = []
    samples = []
    reason = "length"
    answer = None
    for _ in range(limit):
        if not current():
            reason = "cancelled"
            break
        sample = forward(dict(payload, previous=previous.copy()))
        samples.append(sample)
        if not current():
            reason = "cancelled"
            break
        answer = message_text(sample["message"])
        if sample["eos"] or answer is not None:
            if answer is None:
                answer = sample["message"]
            reason = "stop"
            break
        previous.append(sample["token"])
    return {
        "reason": reason,
        "steps": samples,
        "text": answer if reason == "stop" else None,
    }


def stepwise(port, images, question):
    started = clock()
    prefix = eval_request(port, incremental(images[:-1], question, True))
    if {"text", "token", "message"}.intersection(prefix):
        raise RuntimeError("unexpected early token")
    bound = clock()
    result = generate_ids(
        lambda data: eval_request(port, data), incremental(images, question), LIMIT
    )
    end = clock()
    return dict(
        prefix=prefix,
        total=end - started,
        tail=end - bound,
        first=result["steps"][0]["elapsed"],
        **result,
    )


def regular(port, images, question):
    payload = incremental(images, question)
    del payload["prepare_only"]
    payload["Options"] = request(images, question, LIMIT)["Options"]
    text = ""
    first = None
    complete = None
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=45)
    try:
        started = clock()
        for e in generate(c, payload):
            if complete is not None:
                # Drain the normal runner to collect authoritative counters.
                # Do not persist or count any following message as the reply.
                continue
            text += e["Content"]
            if text and first is None:
                first = clock() - started
            visible = message_text(text)
            if visible is not None:
                text = visible
                complete = clock() - started
        drained = clock() - started
        return {
            "total": complete if complete is not None else drained,
            "drained": drained,
            "first": first,
            "text": text,
            "reason": "stop"
            if complete is not None or e["DoneReason"] == 0
            else "length",
            "tokens": e["PromptEvalCount"],
            "cached": e["PromptEvalCachedCount"],
            "generated": e["EvalCount"],
        }
    finally:
        c.close()


def run(binary, tag, dataset):
    assert "AC Power" in power()
    data = json.loads((OUT / (dataset + ".input.json")).read_text())
    for key, value in data["pool"].items():
        assert hashlib.sha256(base64.b64decode(value, validate=True)).hexdigest() == key
    cases = data["cases"]
    random.Random(897).shuffle(cases)
    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, json.loads((OUT / "frames.json").read_text())[32:36])
        runner = runnerport(tag)
        for i, case in enumerate(cases):
            if i % 10 == 0 and "AC Power" not in power():
                raise RuntimeError("AC required")
            images = [data["pool"][key] for key in case["keys"]]
            row = dict(case)
            order = [regular, stepwise] if i % 2 else [stepwise, regular]
            for fn in order:
                row[fn.__name__] = fn(runner, images, case["question"])
            print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
    print(len(cases), power())


if __name__ == "__main__":
    run(*sys.argv[1:])
