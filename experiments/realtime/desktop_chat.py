"""A portable Ollama adapter. Explicitly bound to the throwaway loopback API."""

import http.client
import json

from bench import MODEL
from desktop_policy import SYSTEM

SCHEMA = {
    "type": "object",
    "properties": {"action": {"type": "string"}},
    "required": ["action"],
    "additionalProperties": False,
}

TOOL = {
    "type": "function",
    "function": {
        "name": "desktop",
        "description": "Issue exactly one primitive mouse/keyboard event, wait, or report DONE. You will observe the resulting screen on the next turn.",
        "parameters": SCHEMA,
    },
}


def tool_packet(q, jpeg, think=False, model=MODEL):
    width, height = q["size"]
    system = SYSTEM + (
        "\nUse exactly ONE call to desktop. Its action argument contains the single line, "
        "including the operation name. Do not narrate. You can only act on the visible application. "
        "Prefer its keyboard shortcuts to aimless clicking. Do not repeat a successful operation. "
        "If the goal is satisfied call desktop with action DONE."
    )
    messages = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": f"Screen {width} by {height} pixels. Task: {q['goal']}",
        },
    ]
    for index, action in enumerate(q["past"]):
        call = {
            "id": f"turn_{index}",
            "function": {"name": "desktop", "arguments": {"action": action}},
        }
        messages.extend(
            [
                {"role": "assistant", "content": "", "tool_calls": [call]},
                {
                    "role": "tool",
                    "tool_name": "desktop",
                    "tool_call_id": call["id"],
                    "content": "Input delivered. Check the resulting state.",
                },
            ]
        )
    if q.get("partial"):
        messages[-1]["content"] += (
            "\nPreviously interrupted inputs (only what was actually sent): "
        )
        messages[-1]["content"] += json.dumps(q["partial"], ensure_ascii=False)
    messages[-1]["images"] = [jpeg]
    return {
        "model": model,
        "messages": messages,
        "tools": [TOOL],
        "think": think,
        "stream": True,
        "keep_alive": "135m",
        "options": {
            "temperature": 0,
            "num_predict": 512 if think else 128,
            "repeat_penalty": 1,
        },
    }


def packet(q, jpeg, think=False, *, prior_views=None):
    state = "\n".join(row.rstrip("\r\n") for row in q["past"]) or "(none)"
    w, h = q["size"]
    content = f"Ubuntu GNOME. Image: {w} x {h}.\nGoal: {q['goal']}\nPrevious inputs, oldest first:\n{state}\nChoose ONE next input based on the screenshot. Respond with a JSON object having only the string field action."
    if q.get("turns"):
        from desktop_dialogue import memo

        content = memo(q) + content
    if q.get("partial"):
        content += "\nPreviously interrupted inputs (only what was actually sent): "
        content += json.dumps(q["partial"], ensure_ascii=False)
    images = [jpeg]
    if prior_views is not None:
        if (
            not isinstance(prior_views, tuple)
            or len(prior_views) > 2
            or not all(isinstance(image, str) for image in prior_views)
        ):
            raise ValueError("invalid observation handoff")
        images = [*prior_views, jpeg]
        content = (
            "Screens are chronological, oldest first. Only the final screen is current.\n"
            + content
        )
    return {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": content, "images": images},
        ],
        "format": SCHEMA,
        "think": think,
        "stream": True,
        "keep_alive": "135m",
        "options": {
            "temperature": 0,
            "repeat_penalty": 1,
            "num_predict": 224 if think else 80,
        },
    }


def read_output(lines, live, progress, tool=False):
    text = ""
    calls = []
    for line in lines:
        if not live():
            return {"reason": "cancelled", "text": None}
        event = json.loads(line)
        if "error" in event:
            raise ValueError("chat error")
        # Deliberately retain no reasoning or private intermediate text.
        delta = event.get("message", {}).get("content", "")
        batch = event.get("message", {}).get("tool_calls") or []
        calls.extend(batch)
        text += delta
        if delta or batch or event.get("done"):
            progress(
                {k: v for k, v in event.items() if k.endswith(("_duration", "_count"))}
            )
        if not live():
            return {"reason": "cancelled", "text": None}
        if not event.get("done"):
            continue
        if event.get("done_reason") != "stop":
            return {"reason": "incomplete", "text": None}
        if tool:
            if len(calls) != 1 or text.strip():
                return {"reason": "invalid", "text": text}
            fn = calls[0].get("function", {})
            args = fn.get("arguments")
            if (
                fn.get("name") != "desktop"
                or not isinstance(args, dict)
                or set(args) != {"action"}
                or not isinstance(args["action"], str)
            ):
                return {"reason": "invalid", "text": text}
            return {"reason": "stop", "text": args["action"]}
        if calls:
            return {"reason": "invalid", "text": text}
        try:
            obj = json.loads(text)
        except ValueError:
            return {"reason": "invalid", "text": text}
        if (
            not isinstance(obj, dict)
            or set(obj) != {"action"}
            or not isinstance(obj["action"], str)
        ):
            return {"reason": "invalid", "text": text}
        return {"reason": "stop", "text": obj["action"]}
    raise EOFError("truncated chat stream")


class OllamaChat:
    def __init__(self, port, think=False, tool=False, model=MODEL, ceiling=None):
        self.port = port
        self.think = think
        self.tool = tool
        self.model = model
        self.ceiling = ceiling

    def run(self, q, jpeg, live, progress, *, prior_views=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            if not live():
                return {"reason": "cancelled", "text": None}
            if prior_views is not None:
                if self.tool:
                    raise ValueError("unsupported observation handoff")
                data = packet(q, jpeg, self.think, prior_views=prior_views)
            else:
                data = (tool_packet if self.tool else packet)(q, jpeg, self.think)
            data["model"] = self.model
            if self.ceiling:
                data["options"]["num_predict"] = self.ceiling
            conn.request(
                "POST",
                "/api/chat",
                json.dumps(data).encode(),
                {"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"chat status {response.status}")
            return read_output(response, live, progress, self.tool)
        finally:
            conn.close()
