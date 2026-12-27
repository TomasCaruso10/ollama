"""Package verified, expressly selected synthetic sessions into a local HTML replay."""

import base64
import hashlib
import json
import math
import sys
from collections import deque
from pathlib import Path

from desktop_audit import verify
from desktop_review import final_state

KEEP = {
    "input": ("kind", "text"),
    "revision": ("id", "reason"),
    "first": ("id", "idx"),
    "progress": ("id", "count"),
    "ask": ("id", "idx", "goal", "reserved_idx"),
    "reserve": ("id", "idx", "goal"),
    "retired": ("id",),
    "withdraw": ("id", "reason"),
    "prime": ("id",),
    "bound": ("id", "idx"),
    "result": ("id", "text", "reason"),
    "orientation": ("id",),
    "reconsider": ("id", "review"),
    "execute": ("id", "op", "args"),
    "interrupted": ("id", "characters_sent", "last_press"),
    "executed": ("id", "characters_sent", "first_press", "last_press"),
    "discard": ("id",),
    "cancel_ack": ("id",),
    "end": ("reason",),
    "idle": ("reason", "observe"),
    "wake": ("origin", "new", "changed"),
    "superseded": ("id",),
    "stalled": (),
    "resumed": (),
}


def src_hash(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode()


def compact(pool):
    """Exact JPEG byte splices. No browser dependencies or image transcoding.

    The wire codec also removes equal edges, but its DEFLATE payload would
    require an asynchronous stream decoder. The offline file uses plain
    base64 of the middle and references one of the preceding eight images.
    """
    recent = deque(maxlen=8)
    result = {}
    for key, encoded in pool.items():
        data = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(data).hexdigest() != key:
            raise ValueError("unknown capture")
        best = 130
        choice = encoded
        for token, old in reversed(recent):
            n = min(len(old), len(data))
            a = b = 0
            for step in (4096, 512, 64, 8):
                while a + step <= n and data[a : a + step] == old[a : a + step]:
                    a += step
                while (
                    a + b + step <= n
                    and data[-b - step : len(data) - b] == old[-b - step : len(old) - b]
                ):
                    b += step
            if a + b > best:
                best = a + b
                middle = base64.b64encode(data[a : len(data) - b]).decode()
                choice = [token, a, b, middle]
        result[key] = choice
        recent.append((key, data))
    return result


def highlights(row, events):
    group = row.get("chapter")
    cue = row.get("cue")
    if not group and not cue:
        return {}
    if not isinstance(group, str) or not group.strip() or len(group) > 42:
        raise ValueError("invalid replay chapter")
    data = {"chapter": group}
    if cue is not None:
        event, number, label = cue
        if (
            event not in KEEP
            or type(number) is not int
            or number < 1
            or not isinstance(label, str)
            or not 0 < len(label) <= 53
        ):
            raise ValueError("invalid replay bookmark")
        matches = [t for t, k, p in events if k == event]
        if number > len(matches):
            raise ValueError("unknown replay bookmark " + str(row.get("path")))
        data["cue"] = [matches[number - 1], label]
    return data


def capture(root, row, pool):
    folder = (root / row["path"]).resolve()
    if not folder.is_relative_to(root.resolve()):
        raise ValueError("not a lab trial")
    report = verify(folder)
    status = final_state(folder)
    if row["status"] not in ("ok", "fail", "partial"):
        raise ValueError("missing manual review")
    if status is not None and status != (row["status"] == "ok"):
        raise ValueError("file outcome mismatch " + row["path"])
    result = json.loads((folder.parent / "backend.json").read_text())
    raw = (folder / "events.jsonl").read_bytes()
    data = [json.loads(line) for line in raw.splitlines()]
    if result["mode"] == "relay":
        from desktop_relay_audit import trace

        trace(data, result["plan"])
    if result.get("carry") is not None:
        from desktop_baton import evidence

        evidence(data, result["carry"])
    start = data[0][0]
    frames, events = [], []
    for t, event, p in data:
        at = round((t - start) * 1000, 1)
        if event in ("frame", "local_frame"):
            sha = p["sha"]
            if sha not in pool:
                img = (folder / (sha + ".jpg")).read_bytes()
                if hashlib.sha256(img).hexdigest() != sha:
                    raise ValueError("evidence changed")
                pool[sha] = base64.b64encode(img).decode()
            frames.append([round((p["captured"] - start) * 1000, 1), p["idx"], sha])
        elif event in KEEP:
            meta = {k: p[k] for k in KEEP[event] if k in p}
            if event == "result" and result["mode"] == "relay":
                backend = p["route"].split(":")[0]
                if backend not in ("mlx", "sse", "chat", "reference"):
                    raise ValueError("unknown relay source")
                meta["adapter"] = backend
            if event == "result" and p.get("steps"):
                meta["steps"] = len(p["steps"])
                if p["steps"][-1].get("adapter"):
                    sources = {x.get("adapter") for x in p["steps"]}
                    if len(sources) != 1 or not sources.issubset(
                        {"ollama", "compatible", "reference", "mlx"}
                    ):
                        raise ValueError("mixed adapters in transaction")
                    meta["adapter"] = p["steps"][-1]["adapter"]
                if p["steps"][-1].get("memory"):
                    meta["memory"] = [idx for _, idx in p["steps"][-1]["memory"]]
                if p["steps"][-1].get("baton"):
                    meta["memory"] = [idx for _, idx, _ in p["steps"][-1]["baton"]]
                if p.get("reason") == "stop":
                    # An imported MLX window numbers its own loopback frames.
                    # The verified baton above carries the camera frame IDs.
                    # Never interpret local changes as additional GUI frames.
                    markers = (
                        () if "window" in p["steps"][-1] else ("changes", "earlier")
                    )
                    for key in markers:
                        ids = p["steps"][-1].get(key)
                        if ids:
                            meta[key] = ids
                    earlier = [
                        idx
                        for key in ("earlier", "memory", "changes")
                        for idx in meta.get(key, [])
                    ]
                    if earlier:
                        sources = {f[1] for f in frames}
                        if (
                            len(earlier) > 8
                            or any(
                                type(idx) is not int
                                or idx not in sources
                                or idx >= p["idx"]
                                for idx in earlier
                            )
                            or len(earlier) != len(set(earlier))
                        ):
                            raise ValueError("invalid visual links")
            if event in ("executed", "interrupted"):
                for key in ("first_press", "last_press"):
                    if meta.get(key) is not None:
                        meta[key] = round((meta[key] - start) * 1000, 1)
            events.append([at, event, meta])
    return {
        "title": row["title"],
        "why": row["why"],
        "status": row["status"],
        "frames": frames,
        "events": events,
        "fingerprint": hashlib.sha256(raw).hexdigest(),
        "duration": math.ceil((data[-1][0] - start) * 1000),
        "goal": data[0][2]["goal"],
        "mode": result["mode"],
        "hz": report["hz"],
        "model": result["backend"],
        "queries": report["queries"],
        "closed": report["closed"],
        "local": report["local_only"],
        "dropped": report["after_cancel"],
        **highlights(row, events),
    }


def build(manifest, target):
    manifest = Path(manifest)
    listing = json.loads(manifest.read_text())
    pool = {}
    cases = [capture(manifest.parent, x, pool) for x in listing]
    if not cases:
        raise ValueError("no trials")
    json_data = json.dumps(
        {"pool": compact(pool), "cases": cases},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    safe = (
        json_data.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    page = Path(__file__).with_name("desktop_evidence.html").read_text()
    code = page.split("<script>", 1)[1].split("</script>", 1)[0].encode()
    page = page.replace("@SCRIPT@", src_hash(code)).replace("@DATA@", safe)
    with Path(target).open("x") as f:
        f.write(page)
    print("Cases", len(cases), "JPEG", len(pool), "bytes", Path(target).stat().st_size)


if __name__ == "__main__":
    build(*sys.argv[1:])
