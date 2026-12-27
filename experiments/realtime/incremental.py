"""Test an exact ordered prefix separately from the final observation."""

import json
import sys

from bench import OUT, ask, call, clock, power, server
from direct import request, runnerport
from next_token import QUESTION


def incremental(frames, question, prepare=False):
    # Same Inkling framing as direct.request, but the question precedes images.
    data = request(frames, question)
    del data["Options"]
    p = data["Prompt"]
    begin = p.index("<|message_user|><|content_image|>")
    text = p.index("<|message_user|><|content_text|>")
    assistant = p.index("<|message_model|>")
    query = p[text:assistant]
    data["Prompt"] = (
        p[:begin] + query + p[begin:text] + ("" if prepare else p[assistant:])
    )
    for m in data["Media"]:
        m["tag_offsets"][0] += len(query.encode())
    data["prepare_only"] = prepare
    return data


def eval_request(port, payload):
    t = clock()
    result = call(port, "/v1/vision/next", payload)
    result["elapsed"] = clock() - t
    return result


def run(binary, tag, profile="off"):
    frames = json.loads((OUT / "frames.json").read_text())
    if profile not in ("off", "profile"):
        raise ValueError("expected off or profile")
    with (
        server(binary, tag, 32 << 20, profile == "profile") as port,
        (OUT / (tag + ".jsonl")).open("x") as f,
    ):
        ask(port, frames[32:36])
        runner = runnerport(tag)
        for j, base in enumerate([0, 15, 7, 20, 27, 40]):
            for reverse in [j % 2 == 0, j % 2 != 0]:
                ids = list(range(base, base + 4))
                if reverse:
                    ids.reverse()
                images = [frames[k] for k in ids]
                prefix = incremental(images[:-1], QUESTION, True)
                full = incremental(images, QUESTION)
                assert full["Prompt"].startswith(prefix["Prompt"])
                first = eval_request(runner, prefix)
                assert "text" not in first and "token" not in first
                last = eval_request(runner, full)
                print(
                    json.dumps({"ids": ids, "prefix": first, "last": last}),
                    file=f,
                    flush=True,
                )
                print(
                    ids,
                    repr(last["text"]),
                    round(first["elapsed"], 3),
                    round(last["elapsed"], 3),
                    first["tokens"],
                    last["cached"],
                    last["tokens"],
                    flush=True,
                )
    print(power())


if __name__ == "__main__":
    run(*sys.argv[1:])
