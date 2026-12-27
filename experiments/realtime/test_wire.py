"""The actual encoder, sockets, IDs, HTTP client and audit, without the GPU."""

import contextlib
import json
import socket
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import worker
from camera import run
from diagnostics import inspect


class ClientProtocol(unittest.TestCase):
    def test_recent_pair_on_unpredictable_path(self):
        incoming = []

        class Instrument(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                incoming.append(data)
                prefix = data["prepare_only"]
                time.sleep(0.037)
                result = {
                    "tokens": 50 if prefix else 60,
                    "cached": 0 if prefix else 50,
                    "eval_us": 37000,
                }
                if not prefix:
                    # Intentionally invalid content; the protocol must not fix it.
                    result.update(token=1, text="opaque")
                output = json.dumps(result).encode()
                with contextlib.suppress(OSError):
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(output)))
                    self.end_headers()
                    self.wfile.write(output)

        with (
            tempfile.TemporaryDirectory() as temp,
            ThreadingHTTPServer(("127.0.0.1", 0), Instrument) as http,
            socket.socket() as listener,
        ):
            root = Path(temp)
            (root / "wire.log").write_text(
                f'msg="mlx runner is ready" port={http.server_port}\n'
            )
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(10)
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            path = root / "trace"
            try:
                with (
                    patch.object(worker, "OUT", root),
                    ThreadPoolExecutor(max_workers=1) as pool,
                ):
                    fut = pool.submit(
                        worker.connect,
                        *listener.getsockname(),
                        0,
                        "wire",
                        "split96_fresh",
                        False,
                    )
                    c, _ = listener.accept()
                    with c, path.open("x") as out:
                        c.settimeout(8)
                        c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                        run(c, out, 10, 4, 96, 2, 1, 9, 1223, 3)
                    fut.result(timeout=10)
            finally:
                http.shutdown()
                thread.join(timeout=5)
            s, records = inspect(path)
        self.assertEqual(s["frames"], 40)
        self.assertEqual(s["lookback"], 3)
        self.assertTrue(all(r["ids"][1] - r["ids"][0] >= 4 for r in records))
        self.assertGreater(s["published"], 2)
        self.assertEqual(s["full_prefix"], len(records))
        self.assertEqual(s["stale_published"], 0)
        self.assertEqual(s["pixel_errors"], 0)
        self.assertEqual(s["current"], [0, len(records)])
        self.assertTrue(all(row["answer"] == "opaque" for row in records))
        self.assertTrue(all(len(row["ids"]) == 2 for row in records))
        self.assertTrue(all("two frames" in x["Prompt"] for x in incoming))
        self.assertTrue(
            all(len(x["Media"]) == (1 if x["prepare_only"] else 2) for x in incoming)
        )


if __name__ == "__main__":
    unittest.main()
