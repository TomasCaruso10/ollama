"""Run from the isolated Mac build root. No model downloads, no action output."""

import contextlib
import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from time import monotonic as clock

MODEL = "inkling-2-mini:latest"
PROMPT = "Fotogramas en orden cronológico. ¿Hacia dónde se desplaza la pelota? Respondé solo IZQUIERDA o DERECHA."
OUT = Path("build/lab")


def call(port, path, data=None, timeout=45):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request(
            "POST" if data else "GET",
            path,
            json.dumps(data).encode() if data else None,
            {"Content-Type": "application/json"},
        )
        r = c.getresponse()
        result = json.loads(r.read())
        if r.status != 200:
            raise RuntimeError(result)
        return result
    finally:
        c.close()


def power():
    return subprocess.check_output(["pmset", "-g", "batt"], text=True).strip()


@contextlib.contextmanager
def server(binary, tag, capacity=0, profile=False, *, supervised=False):
    # Restrict discovery to the requested manifest. Never create, push or prune.
    store = Path.home() / ".ollama/models"
    target = (OUT / "models").resolve()
    manifest = Path("manifests-v2/ollama.com/library/inkling-2-mini")
    target.mkdir(exist_ok=True, parents=True)
    if not (target / manifest).exists():
        shutil.copytree(store / manifest, target / manifest)
    if not (target / "blobs").exists():
        (target / "blobs").symlink_to(store / "blobs", target_is_directory=True)
    assert (target / "blobs").resolve() == (store / "blobs").resolve()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = dict(
        os.environ,
        OLLAMA_HOST=f"127.0.0.1:{port}",
        OLLAMA_MODELS=str(target),
        OLLAMA_NO_CLOUD="1",
        OLLAMA_NOPRUNE="1",
        OLLAMA_NOHISTORY="1",
        OLLAMA_MLX_VISION_CACHE_BYTES=str(capacity),
        OLLAMA_MLX_VISION_PROFILE=str(int(profile)),
    )
    with (OUT / (tag + ".log")).open("xb") as log:
        argv=["./ollama-"+binary,"serve"]
        if supervised:
            argv=[sys.executable,"-I",str(Path(__file__).with_name("desktop_guard.py").resolve()),binary]
        p = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE if supervised else None,
            env=env,
            start_new_session=True,
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(120):
                if p.poll() is not None:
                    raise RuntimeError("server exited")
                try:
                    tags = call(port, "/api/tags", timeout=2)
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise TimeoutError("server startup")
            if not any(m["name"] == MODEL for m in tags["models"]):
                raise ValueError(tags)
            yield port
        finally:
            if p.poll() is None:
                with contextlib.suppress(OSError, ValueError, RuntimeError):
                    call(
                        port,
                        "/api/generate",
                        {"model": MODEL, "keep_alive": 0},
                        timeout=12,
                    )
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
            if supervised:
                p.stdin.close()


def body(frames, prompt=PROMPT, limit=80):
    return {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt, "images": frames}],
        "stream": True,
        "think": False,
        "format": {"type": "string"},
        # Direct runner calls do not refresh the outer server lease. Allow
        # the 2h feed plus startup slack; server() unloads it on teardown.
        "keep_alive": "135m",
        "options": {"temperature": 0, "num_predict": limit},
    }


def ask(port, frames, prompt=PROMPT):
    t = clock()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
    try:
        c.request(
            "POST",
            "/api/chat",
            json.dumps(body(frames, prompt)).encode(),
            {"Content-Type": "application/json"},
        )
        text = ""
        first = None
        for line in c.getresponse():
            row = json.loads(line)
            if "error" in row:
                raise ValueError(row["error"])
            text += row.get("message", {}).get("content", "")
            if text and first is None:
                first = clock() - t
            if row.get("done"):
                return dict(
                    text=text,
                    total=clock() - t,
                    first=first,
                    **{
                        k: v
                        for k, v in row.items()
                        if k.endswith(("_duration", "_count", "_reason"))
                    },
                )
        raise EOFError("no done")
    finally:
        c.close()


def run(binary, tag, capacity, profile, count):
    frames = json.loads((OUT / "frames.json").read_text())
    print(tag, power(), flush=True)
    with (
        server(binary, tag, int(capacity), bool(int(profile))) as port,
        (OUT / (tag + ".jsonl")).open("x") as f,
    ):
        windows = [[32, 33, 34, 35]]
        for i in range(int(count)):
            w = list(range(i, i + 4))
            windows.extend((w, w[::-1]))
        for j, w in enumerate(windows):
            result = ask(port, [frames[k] for k in w])
            print(json.dumps(dict(seq=j, ids=w, **result)), file=f, flush=True)
            print(
                j,
                w,
                result["text"],
                round(result["total"], 3),
                result.get("eval_count"),
                flush=True,
            )
        print(call(port, "/api/ps")["models"][0].get("size_vram"))
    print(power(), flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
