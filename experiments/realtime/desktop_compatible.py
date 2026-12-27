"""Chat Completions/SSE compatibility check against Ollama loopback only.

No account, API key, browser, remote image reference, or external request.
Host restrictions belong to this lab's deployment, not the shared protocol.
"""

import http.client
import json

from bench import MODEL
from desktop_chat import SCHEMA, packet, read_output


def compatible_request(q, jpeg, model, *, prior_views=None):
    standard = packet(q, jpeg, prior_views=prior_views)
    system, user = standard["messages"]
    return {
        "model": model,
        "messages": [
            system,
            {
                "role": "user",
                "content": [
                    *(
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/jpeg;base64," + image},
                        }
                        for image in user["images"]
                    ),
                    {"type": "text", "text": user["content"]},
                ],
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "input", "strict": True, "schema": SCHEMA},
        },
        "reasoning_effort": "none",
        "max_tokens": 192,
        "temperature": 0,
        "stream": True,
    }


def translated(lines):
    reason = None
    for raw in lines:
        if len(raw) > 1 << 20:
            raise ValueError("SSE record too large")
        if not raw.strip() or raw.startswith(b":"):
            continue
        if not raw.startswith(b"data:"):
            raise ValueError("invalid SSE")
        data = raw[5:].strip()
        if data == b"[DONE]":
            if reason is None:
                raise ValueError("no finish reason")
            yield json.dumps({"done": True, "done_reason": reason})
            return
        obj = json.loads(data)
        choices = obj.get("choices", [])
        if "error" in obj:
            raise ValueError("completion transport error")
        if not choices and "usage" in obj:
            continue
        if len(choices) != 1 or choices[0].get("index", 0) != 0 or reason is not None:
            raise ValueError("invalid choice or repeated finish")
        entry = choices[0]
        delta = entry.get("delta", {})
        if delta.get("tool_calls") or delta.get("function_call"):
            raise ValueError("unexpected action channel")
        # Never forward or record non-output fields such as model reasoning.
        value = delta.get("content") or ""
        if not isinstance(value, str):
            raise TypeError("invalid text")
        if value:
            yield json.dumps({"message": {"content": value}})
        reason = entry.get("finish_reason")
    raise EOFError("premature end of SSE stream")


class Compatible:
    def __init__(self, port, model=MODEL, *, effort="none", ceiling=192):
        self.port = port
        self.model = model
        self.effort = effort
        self.ceiling = ceiling

    def run(self, q, jpeg, live, progress, *, prior_views=None):
        if not live():
            return {"reason": "cancelled", "text": None}
        payload = compatible_request(q, jpeg, self.model, prior_views=prior_views)
        payload.update(reasoning_effort=self.effort, max_tokens=self.ceiling)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            conn.request(
                "POST",
                "/v1/chat/completions",
                json.dumps(payload).encode(),
                {"Content-Type": "application/json", "Accept": "text/event-stream"},
            )
            response = conn.getresponse()
            if response.status != 200 or not response.getheader(
                "Content-Type", ""
            ).startswith("text/event-stream"):
                raise RuntimeError(f"unexpected SSE status: {response.status}")
            return read_output(translated(response), live, progress)
        finally:
            conn.close()
