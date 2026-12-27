#!/usr/bin/env bash
# Start the existing console and Terra runner on Ubuntu. Read a single secret
# from a pipe, only in the child that becomes the runner. No desktop settings.
set +x
set -euo pipefail
umask 077
unset OPENAI_API_KEY
cd "$(dirname "$0")/../.."
runner=build/ollama-visual
ledger=build/lab/practice/_terra_budget
if [[ $# != 2 || -t 0 || ! -x $runner || ! -d $ledger || ! -f $ledger/.lock ]]; then
    echo 'Pipe the API key to: bash experiments/realtime/desktop_voice.sh PROGRAM AUDIO_HELPERS (requires the built runner and existing ledger)' >&2
    exit 2
fi
if [[ ! -f $2/f9_audio.py || ! -f $2/f9_turn.py ]]; then
    echo 'Missing local audio helpers' >&2
    exit 2
fi

port=$(python3 -c 'import socket
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    print(s.getsockname()[1])')
(
    IFS= read -r OPENAI_API_KEY || [[ -n ${OPENAI_API_KEY:-} ]]
    [[ -n $OPENAI_API_KEY ]]
    export OPENAI_API_KEY
    exec "$runner" runner --vision-provider terra --vision-ledger "$ledger" --port "$port" </dev/null
) <&0 &
pid=$!
exec </dev/null
finish() {
    kill "$pid" 2>/dev/null || :
    wait "$pid" || :
}
trap finish EXIT
python3 - "$pid" "$port" <<'PY'
import os
import socket
import sys
import time

for _ in range(100):
    try:
        os.kill(int(sys.argv[1]), 0)
    except ProcessLookupError:
        sys.exit("Runner failed to start")
    try:
        with socket.create_connection(("127.0.0.1", int(sys.argv[2])), 0.2):
            break
    except OSError:
        time.sleep(0.05)
else:
    sys.exit("Runner did not start listening")
PY
kill -0 "$pid"
python3 -B -u experiments/realtime/desktop_console.py "$1" 127.0.0.1 127.0.0.1 \
    --watch --terra-port "$port" --voice-source "$2"
