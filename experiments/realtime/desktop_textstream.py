"""Source-neutral text ingress. No audio capture, ASR, network or actions.

One producer per open pipe, utterances numbered strictly increasingly.
The sender marks *start* immediately and may send complete replacement
hypotheses before a single committed *final*. A superseded utterance
cannot reclaim the keyboard by finishing late. Keep the pipe open while
the goal is active: stop or EOF shuts down the consuming trial.
"""

import json
import sys
from dataclasses import dataclass

LIMIT = 2**53 - 1
MAX_LINE = 16384


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def decode(line):
    if not isinstance(line, str) or len(line) > MAX_LINE or not line.endswith("\n"):
        raise ValueError("invalid record")
    try:
        return json.loads(line, object_pairs_hook=unique)
    except (RecursionError, ValueError) as e:
        raise ValueError("invalid record") from e


@dataclass
class TextStream:
    utterance: int = 0
    revision: int = 0
    status: str = "empty"

    def offer(self, item):
        if self.status == "stop":
            raise ValueError("stream terminated")
        if not isinstance(item, dict):
            raise TypeError("bad input")
        if item == {"event": "stop"}:
            self.status = "stop"
            return "stop", ""
        key = {"utterance", "revision", "event"}
        event = item.get("event")
        if event not in ("start", "partial", "final", "cancel"):
            raise ValueError("bad event")
        if event in ("partial", "final"):
            key.add("text")
        if set(item) != key:
            raise ValueError("unexpected field")
        t = item["utterance"]
        r = item["revision"]
        if (
            type(t) is not int
            or type(r) is not int
            or not (1 <= t <= LIMIT and 0 <= r <= LIMIT)
        ):
            raise ValueError("invalid sequence")
        if (event == "start") != (r == 0):
            raise ValueError("invalid start")
        text = item.get("text", "")
        if (
            not isinstance(text, str)
            or len(text) > 2048
            or (event == "final" and not text.strip())
        ):
            raise ValueError("invalid message")
        text.encode("utf-8", errors="strict")
        if t < self.utterance:
            return None
        if t > self.utterance:
            if event != "start":
                raise ValueError("no start")
            self.utterance = t
            self.revision = 0
            self.status = "open"
            return "draft", ""
        if event == "cancel":
            # Explicit current stop dominates all pending revisions (even
            # a final already delivered). Starts of the same id are replays.
            if self.status == "cancel":
                return None
            self.status = "cancel"
            self.revision = max(r, self.revision)
            return "draft", ""
        if self.status != "open" or r <= self.revision:
            return None
        self.revision = r
        if event == "final":
            self.status = "final"
            return "commit", text
        return "draft", text


def snapshots(source):
    receiver = TextStream()
    while True:
        line = source.readline(MAX_LINE + 1)
        if not line:
            yield "stop", ""
            return
        step = receiver.offer(decode(line))
        if step is not None:
            yield step
            if step[0] == "stop":
                return


def write(source, target):
    closed = False
    try:
        for kind, text in snapshots(source):
            target.write(
                json.dumps({"kind": kind, "text": text}, ensure_ascii=False) + "\n"
            )
            target.flush()
            closed = kind == "stop"
    finally:
        if not closed:
            target.write('{"kind":"stop"}\n')
            target.flush()


if __name__ == "__main__":
    try:
        write(sys.stdin, sys.stdout)
    except (ValueError, TypeError):
        sys.exit("stream closed: invalid text record")
    except BrokenPipeError:
        sys.exit(1)
