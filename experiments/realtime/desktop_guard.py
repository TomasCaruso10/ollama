"""Lifespan of the disposable, loopback-only test server.

The experiment owner is the sole writer of an empty pipe. No network protocol,
pid file, recovery service or external process lookup. On EOF, close only the
new private session created by bench.server and reap its child. This is not a
guarantee if the supervisor itself is killed by SIGKILL.
"""

import os
import re
import select
import signal
import stat
import subprocess
import sys
from pathlib import Path


def launch(command, reader):
    if os.getsid(0) != os.getpid() or os.getpgrp() != os.getpid():
        raise RuntimeError("requires a new process session")
    if not stat.S_ISFIFO(os.fstat(reader).st_mode):
        raise RuntimeError("requires dedicated control pipe")
    finishing = False

    def stop(*_):
        nonlocal finishing
        finishing = True

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, stop)
    # Reading is unnecessary: EOF or any unexpected data ends the lease.
    if finishing or select.select([reader], [], [], 0)[0]:
        return 0
    child = subprocess.Popen(command, stdin=subprocess.DEVNULL, close_fds=True)
    try:
        while not finishing:
            status = child.poll()
            if status is not None:
                return status
            if select.select([reader], [], [], 0.3)[0]:
                break
    finally:
        if child.poll() is None:
            # The private group belongs to us throughout this call; include
            # any runner. The signal handler above never performs I/O.
            os.killpg(os.getpid(), signal.SIGTERM)
            try:
                child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    return 0


def command(binary, endpoint):
    if not re.fullmatch(r"realtime[0-9]{1,5}", binary):
        raise ValueError("expected a local experimental build")
    if not re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}", endpoint):
        raise ValueError("expected private loopback")
    port = int(endpoint.split(":")[1])
    if not 0 < port <= 65535 or port == 11434:
        raise ValueError("not an experimental port")
    path = Path("ollama-" + binary)
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing local build")
    return ["./" + path.name, "serve"]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("expected a single experiment binary identifier")
    sys.exit(
        launch(command(sys.argv[1], os.environ["OLLAMA_HOST"]), sys.stdin.fileno())
    )
