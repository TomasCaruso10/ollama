"""Render *evidence of input* in event order. No knowledge of UI state.

A partial physical event has an "after" cursor into the list of completed
inputs. A key that is not shown as delivered is never included. Repeated
events, wrong commands, trailing spaces and concurrent partial events keep
their order. Nothing in this module grants authority to send an event.
"""

import json

MAX_EVENTS = 32


def ordered(q):
    earlier = q["past"]
    partial = q.get("partial", [])
    if not isinstance(earlier, list) or not isinstance(partial, list):
        raise TypeError("need public lists")
    result = []
    pos = 0
    for part in partial:
        at = part["after"]
        if type(at) is not int or not pos <= at <= len(earlier):
            raise ValueError("invalid input position")
        if (
            not isinstance(part.get("op"), str)
            or type(part.get("events")) is not int
            or part["events"] < 1
        ):
            raise ValueError("missing physical evidence")
        if not set(part) <= {"after", "op", "events", "sent"}:
            raise ValueError("unexpected input metadata")
        if part["op"] == "TYPE":
            if not isinstance(part.get("sent"), str):
                raise ValueError("lost partial text")
        elif "sent" in part:
            raise ValueError("phantom text")
        result.extend(earlier[pos:at])
        result.append(part.copy())
        pos = at
    result.extend(earlier[pos:])
    if not all(isinstance(item, str) for item in earlier):
        raise ValueError("not a literal input")
    return result


def context(q, limit=MAX_EVENTS):
    if not 1 <= limit <= MAX_EVENTS:
        raise ValueError("invalid history capacity")
    events = ordered(q)
    count = len(events)
    start = max(0, count - limit)
    timeline = []
    for idx, item in enumerate(events[start:], start + 1):
        if isinstance(item, str):
            text = "delivered " + json.dumps(item, ensure_ascii=False)
        else:
            text = "interrupted " + json.dumps(item, ensure_ascii=False, sort_keys=True)
        timeline.append(f"{idx}. {text}")
    w, h = q["size"]
    previous = "\n".join(timeline) or "(none)"
    from desktop_dialogue import memo

    prior = memo(q)
    return (
        f"Ubuntu GNOME. Image: {w} x {h}.\n"
        f"Input record, oldest to newest ({start} earlier events omitted). "
        "Interrupted means only the logged part was sent. The screenshot comes AFTER these inputs.\n"
        f"{previous}\n{prior}Current user goal: {q['goal']}\n"
        "Choose ONE next input based on the screenshot. Respond with a JSON object having only the string field action."
    )
