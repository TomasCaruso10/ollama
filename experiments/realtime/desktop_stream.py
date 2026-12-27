"""Structured, bounded token stream. No implicit completion on transport EOF."""

import json

from continuation import BOUNDARIES, message_text


def read_steps(lines, live, progress, limit, one_line=False):
    for index, line in enumerate(lines):
        if not live():
            return {"reason": "cancelled", "text": None}
        row = json.loads(line)
        if index >= limit or index != row["step"]:
            raise ValueError("bad step sequence")
        progress(row)
        if not live():
            return {"reason": "cancelled", "text": None}
        finish = row["finish"]
        if finish == "length":
            return {"reason": "length", "text": None}
        if finish == "eos" and row["eos"]:
            return {"reason": "stop", "text": row["message"]}
        if finish == "stop":
            text = message_text(row["message"])
            if one_line and "\n" in row["message"]:
                raw = row["message"] if text is None else text
                text = raw.partition("\n")[0]
            if text is None:
                raise ValueError("missing response boundary")
            return {"reason": "stop", "text": text}
        if finish or row["eos"]:
            raise ValueError("invalid response boundary")
    raise EOFError("truncated generation")


def stream(conn, prompt, live, progress, limit=40, one_line=False):
    if not live():
        return {"reason": "cancelled", "text": None}
    stops = list(BOUNDARIES)
    if one_line:
        stops.append("\n")
    body = dict(prompt, stream_steps=limit, stop=stops)
    conn.request(
        "POST",
        "/v1/vision/next",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    resp = conn.getresponse()
    if resp.status != 200 or resp.getheader("Content-Type") != "application/x-ndjson":
        raise RuntimeError((resp.status, resp.read(200)))
    return read_steps(resp, live, progress, limit, one_line)
