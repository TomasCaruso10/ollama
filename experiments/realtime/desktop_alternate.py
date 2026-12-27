"""Independent backend interchange control, not required by the main engine.

Run against the previously validated, private Core ML + Metal lab, in text
mode only. One reference process per setup; loopback only. No modification
to the reference, no installation, no speaker or microphone. A cancellation
discards the result; a fresh process on the next request prevents cancelled
text leaking into that request, not instant preemption on this backend.
"""

import base64
import contextlib
import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from bench import call, power
from desktop_node import GUIDE, Inbox
from desktop_wire import Wire

REFERENCE = "bda3661b451fbe9b2d3ee6a2d7211abbe0694aec4ad94288aab19045a9117d8d"


def query(q):
    w, h = q["size"]
    return (
        f"Screen: {w} x {h} pixels. User goal: {q['goal']}\n"
        f"Previous inputs: {json.dumps(q['past'], ensure_ascii=False)}\n"
        f"Interrupted: {json.dumps(q.get('partial', []), ensure_ascii=False)}\n"
        "Next single input:"
    )


def read_stream(stream, live, progress):
    parts = []
    for row in stream:
        if not live():
            return {"reason": "cancelled", "text": None}
        if not row.strip():
            continue
        if len(row) > 1 << 20 or not row.startswith(b"data: "):
            raise ValueError("invalid response stream")
        if row.strip() == b"data: [DONE]":
            return {"reason": "stop" if parts else "empty", "text": "".join(parts)}
        fragment = json.loads(row[6:])
        if fragment.get("error"):
            raise RuntimeError("backend decode error")
        value = fragment.get("content", "")
        if not isinstance(value, str):
            raise TypeError("invalid content")
        if value:
            if len(parts) >= 256:
                return {"reason": "incomplete", "text": None}
            parts.append(value)
            progress({"delta": len(value)})
    raise EOFError("backend stream incomplete")


class Alternate:
    def __init__(self, base):
        self.bin = base / "build-ack2212/bin/llama-omni-server"
        self.model = base / "models/MiniCPM-o-4_5-Q4_K_M.gguf"
        if (
            hashlib.sha256(self.bin.read_bytes()).hexdigest() != REFERENCE
            or not self.model.is_file()
        ):
            raise ValueError("wrong reference build")
        self.stack = contextlib.ExitStack()
        self.reset_needed = True

    def reset(self, live=lambda: True):
        self.reset_needed = True
        self.stack.close()
        if not live():
            return False
        self.directory = Path(
            self.stack.enter_context(tempfile.TemporaryDirectory(prefix="reference-"))
        )
        self.round = 0
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = self.port = s.getsockname()[1]
        log = self.stack.enter_context((self.directory / "server.log").open("wb"))
        args = [
            str(self.bin),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "-m",
            str(self.model),
            "-ngl",
            "99",
            "-c",
            "8192",
            "--seed",
            "42",
            "--temp",
            "0.2",
        ]
        proc = subprocess.Popen(
            args,
            cwd=self.directory,
            env={**os.environ, "TMPDIR": str(self.directory)},
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        self.stack.callback(self.finish, proc)
        deadline = time.monotonic() + 45
        while proc.poll() is None and time.monotonic() < deadline:
            if not live():
                self.stack.close()
                return False
            try:
                if call(port, "/v1/health", timeout=2)["status"] == "ok":
                    break
            except (
                OSError,
                KeyError,
                ValueError,
                RuntimeError,
                http.client.HTTPException,
            ):
                pass
            time.sleep(0.12)
        else:
            raise RuntimeError("reference failed to load")
        if not live():
            self.stack.close()
            return False
        self.post(
            "omni_init",
            media_type=2,
            duplex_mode=False,
            use_tts=False,
            vision_backend="coreml",
            output_dir=str(self.directory / "voice"),
            voice_clone_prompt="<|im_start|>system\n" + GUIDE,
            assistant_prompt="<|im_end|>\n<|im_start|>user\n",
        )
        if not live():
            self.stack.close()
            return False
        self.prefill(0)
        self.reset_needed = False
        return True

    def finish(self, proc):
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        lines = (
            (self.directory / "server.log")
            .read_text(errors="replace")
            .lower()
            .splitlines()
        )
        print(
            "rounds",
            self.round,
            "visual",
            sum("vision use" in s for s in lines),
            "Core ML lines",
            sum("coreml" in s for s in lines),
            "text",
            sum("user_text" in s for s in lines),
        )

    def close(self):
        self.stack.close()

    def post(self, endpoint, **body):
        reply = call(self.port, "/v1/stream/" + endpoint, body)
        if not reply.get("success"):
            raise RuntimeError("reference rejected " + endpoint)

    def prefill(self, idx, image="", text=""):
        self.post(
            "prefill",
            cnt=idx,
            audio_path_prefix="",
            img_path_prefix=image,
            text=text,
            max_slice_nums=1,
        )

    def run(self, q, jpeg, live, progress):
        if not live() or (self.reset_needed and not self.reset(live)):
            return {"reason": "cancelled", "text": None}
        self.reset_needed = True
        if not live():
            return {"reason": "cancelled", "text": None}
        path = self.directory / f"shot{self.round}.jpg"
        path.write_bytes(base64.b64decode(jpeg, validate=True))
        # The reference handles image and text with mutually exclusive
        # branches: send distinct inputs before requesting one completion.
        self.prefill(self.round * 2 + 1, image=str(path))
        if not live():
            return {"reason": "cancelled", "text": None}
        self.prefill(self.round * 2 + 2, text=query(q))
        if not live():
            return {"reason": "cancelled", "text": None}
        data = {
            "stream": True,
            "debug_dir": str(self.directory),
            "round_idx": self.round,
        }
        with contextlib.closing(
            http.client.HTTPConnection("127.0.0.1", self.port, timeout=50)
        ) as c:
            c.request(
                "POST",
                "/v1/stream/decode",
                json.dumps(data).encode(),
                {"Content-Type": "application/json"},
            )
            response = c.getresponse()
            if response.status != 200 or not response.getheader(
                "Content-Type", ""
            ).startswith("text/event-stream"):
                raise RuntimeError("invalid reference reply")
            answer = read_stream(response, live, progress)
        self.round += 1
        self.reset_needed = not live() or answer["reason"] != "stop"
        return answer


class ReferenceInbox(Inbox):
    def accept(self, packet):
        if packet["event"] == "reset":
            with self.cv:
                if self.active or self.waiting:
                    raise RuntimeError("unfinished reference request")
                self.backend.reset()
        super().accept(packet)


def main(host, port, base):
    if "AC Power" not in power():
        raise RuntimeError("AC required")
    with socket.create_connection((host, int(port)), timeout=20) as sock:
        wire = Wire(sock)
        wire.send(
            "ready", backend="MiniCPM-o 4.5", binary=REFERENCE[:12], mode="alternate"
        )
        with contextlib.closing(Alternate(Path(base).resolve())) as alternate:
            ReferenceInbox(wire, alternate).serve()


if __name__ == "__main__":
    main(*sys.argv[1:])
