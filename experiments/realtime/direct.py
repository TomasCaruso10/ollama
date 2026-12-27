"""MLX runner wire protocol, no grammar or filtering. Inkling-specific framing."""

import http.client
import json
import re
import sys

from bench import OUT, ask, clock, power, server


def request(images, question, limit=1):
    prompt = "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
    media = []
    for i, data in enumerate(images):
        prompt += "<|message_user|><|content_image|>"
        media.append(
            {
                "id": i,
                "Kind": "image",
                "data": data,
                "tag_offsets": [len(prompt.encode())],
            }
        )
        prompt += f"[img-{i}]<|end_message|>"
    prompt += (
        "<|message_user|><|content_text|>"
        + question
        + "<|end_message|><|message_model|><|content_text|>"
    )
    return {
        "Prompt": prompt,
        "Media": media,
        "Options": {
            "temperature": 0,
            "top_p": 1,
            "repeat_penalty": 1,
            "num_predict": limit,
        },
    }


def generate(c, req):
    c.request(
        "POST",
        "/v1/completions",
        json.dumps(req).encode(),
        {"Content-Type": "application/json"},
    )
    r = c.getresponse()
    if r.status != 200:
        raise ValueError(r.read()[:400])
    for line in r:
        e = json.loads(line)
        if e.get("Error"):
            raise ValueError(e["Error"])
        yield e
        if e["Done"]:
            return
    raise EOFError("missing done")


def query(port, images, question, limit=1):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
    t = clock()
    text = ""
    try:
        for e in generate(c, request(images, question, limit)):
            text += e["Content"]
        return dict(
            text=text,
            elapsed=clock() - t,
            **{k: v for k, v in e.items() if k.startswith(("Prompt", "Eval", "Done"))},
        )
    finally:
        c.close()


def runnerport(tag):
    return int(
        re.findall(
            r'mlx runner is ready" port=(\d+)', (OUT / (tag + ".log")).read_text()
        )[-1]
    )


def run(binary, tag):
    frames = json.loads((OUT / "frames.json").read_text())
    with server(binary, tag, 32 << 20) as port, (OUT / (tag + ".jsonl")).open("x") as f:
        ask(port, frames[32:36])
        runner = runnerport(tag)
        for question in [
            "Ball motion, left or right? One letter: L or R.",
            "Direction? L/R",
        ]:
            for seq in ([0, 1, 2, 3], [3, 2, 1, 0], [15, 16, 17, 18], [18, 17, 16, 15]):
                for w in (seq, seq[::3]):
                    row = query(runner, [frames[j] for j in w], question)
                    print(
                        json.dumps(dict(q=question, ids=w, **row)), file=f, flush=True
                    )
                    print(
                        w,
                        repr(row["text"]),
                        round(row["elapsed"], 3),
                        row["PromptEvalCount"],
                        row["PromptEvalCachedCount"],
                        flush=True,
                    )
    print(power())


if __name__ == "__main__":
    run(*sys.argv[1:])
