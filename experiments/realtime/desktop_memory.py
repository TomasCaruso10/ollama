"""Small observational history. Never infer a click, an effect or a task state.

Only the screen owner can confirm which command reached the input device.
A model result that has not been acknowledged cannot enter the next prompt.
The format-free Timeline can be shared by local and remote clients.
"""

import json
from collections import deque
from dataclasses import dataclass

from desktop_session import Persistent


@dataclass(frozen=True)
class Before:
    request: int
    frame: int
    history: tuple
    data: str
    reply: str
    changes: tuple = ()


class Timeline:
    def __init__(self, depth, *, anchor=False):
        if anchor and depth != 2:
            raise ValueError("anchoring needs two history slots")
        self.anchor = anchor
        if not 0 <= depth <= 2:
            raise ValueError("too many views")
        self.visible = deque(maxlen=depth)
        self.goal = self.pending = None

    def clear(self):
        self.visible.clear()
        self.goal = self.pending = None

    def begin(self, q):
        key = (
            q["seq"],
            q["goal"],
            tuple(q["size"]),
            q.get("focus"),
            json.dumps(q.get("partial", []), sort_keys=True),
        )
        if key != self.goal:
            self.clear()
        self.goal = key
        prior, self.pending = self.pending, None
        sent = tuple(q["past"])
        receipt = q.get("receipt")
        if "receipt" in q and (type(receipt) is not int or not 0 <= receipt < q["id"]):
            raise ValueError("invalid physical receipt")
        if prior is not None and (
            sent == prior.history + (prior.reply,)
            and (receipt is None or receipt == prior.request)
            and q["idx"] > prior.frame
            and q["id"] > prior.request
        ):
            if self.anchor and len(self.visible) == 2:
                self.visible.pop()
            self.visible.append(prior)
        if self.visible:
            last = self.visible[-1]
            if (
                sent != last.history + (last.reply,)
                or (receipt is not None and receipt != last.request)
                or q["idx"] <= last.frame
                or q["id"] <= last.request
            ):
                self.visible.clear()
        return list(self.visible)

    def offer(self, q, jpeg, answer, *, changes=()):
        if answer.get("reason") == "stop" and isinstance(answer.get("text"), str):
            self.pending = Before(
                q["id"],
                q["idx"],
                tuple(q["past"]),
                jpeg,
                answer["text"],
                tuple(changes),
            )


def literal(x):
    return x.replace("<|", r"\u003c|")


def pack(q, jpeg, guide, previous):
    """Inkling chat framing. Older observations precede their actual inputs."""
    w, h = q["size"]
    count = len(q["past"]) - len(previous)
    if count < 0 or [p.reply for p in previous] != q["past"][count:]:
        raise ValueError("unconfirmed commands")
    prompt = (
        "<|message_system|><|content_text|>" + guide + "\n"
        "The last screenshot is current. Earlier screenshots show the state before "
        "the corresponding physical input. Inspect the actual effect; avoid repeating "
        "an input that did not help. Output the next event, no other text."
        "<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
        "<|message_user|><|content_text|>"
        f"Screen {w} x {h}. User request: {literal(q['goal'])}"
    )
    if count:
        prompt += "\nEarlier inputs, oldest first: " + literal(
            json.dumps(q["past"][:count], ensure_ascii=False)
        )
    if q.get("partial"):
        prompt += "\nInterrupted events: " + literal(
            json.dumps(q["partial"], ensure_ascii=False)
        )
    prompt += "<|end_message|>"
    media = []
    for i, frame in enumerate([*(x.data for x in previous), jpeg]):
        prompt += "<|message_user|><|content_image|>"
        media.append(
            {
                "id": i,
                "Kind": "image",
                "data": frame,
                "tag_offsets": [len(prompt.encode())],
            }
        )
        prompt += f"[img-{i}]<|end_message|><|message_model|><|content_text|>"
        if i < len(previous):
            prompt += (
                literal(previous[i].reply)
                + "<|end_message|><|content_model_end_sampling|>"
            )
    return {"Prompt": prompt, "Media": media}


class Recollection(Persistent):
    def __init__(self, port, guide, depth):
        super().__init__(port, None)
        self.guide = guide
        self.tape = Timeline(depth)

    def reset_epoch(self):
        self.tape.clear()

    def run(self, q, jpeg, live, progress):
        previous = self.tape.begin(q)
        payload = pack(q, jpeg, self.guide, previous)

        def steps(p):
            if p.get("step") == 0:
                p["memory"] = [[x.request, x.frame] for x in previous]
            progress(p)

        result = self.decode(None, payload, live, steps)
        if live():
            self.tape.offer(q, jpeg, result)
        return result
