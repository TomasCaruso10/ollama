"""Prepare the exact image-first prefix, before accepting a user instruction.

This is a scheduling alternative to the encoder-only follower. It is
deliberately independent of the user, the desktop and the requested action.
Nothing from this request may be interpreted as an action. The live request
still carries the entire, latest observation and authoritative prompt.
"""

import base64
import http.client
import json
from urllib.error import URLError

from direct import request
from incremental import eval_request


def image_prefix(jpeg):
    payload = request([base64.b64encode(jpeg).decode("ascii")], "")
    marker = "<|message_user|><|content_text|>"
    before, sep, end = payload["Prompt"].partition(marker)
    if not sep or end != "<|end_message|><|message_model|><|content_text|>":
        raise ValueError("incompatible message framing")
    del payload["Options"]
    return dict(payload, Prompt=before + sep, prepare_only=True)


def warm(port, raw):
    try:
        r = eval_request(port, image_prefix(raw))
    except (URLError, http.client.HTTPException, json.JSONDecodeError) as e:
        raise RuntimeError("cannot warm frame") from e
    if (
        not r.get("tokens")
        or not 0 <= r.get("cached", -1) <= r["tokens"]
        or {"message", "finish", "step", "token", "text", "eos"}.intersection(r)
    ):
        raise ValueError("invalid image prefill")
    return {"hit": not r.get("encoded", 0), "context": r}
