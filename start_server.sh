#!/usr/bin/env sh
# Start the 2Moons server on Linux/macOS. Works from any folder: paths are relative to this script.
#   ./start_server.sh            (or: sh start_server.sh)

ROOT="$(cd "$(dirname "$0")" && pwd)"
SERVER="$ROOT/server"

if [ ! -f "$SERVER/run_server.py" ]; then
    echo
    echo "  server/run_server.py was not found next to this script:"
    echo "    $SERVER"
    echo "  Keep start_server.sh in the server's root folder, beside the \"server\" folder."
    echo
    exit 1
fi

# Game data: share/ and script/ in the root folder (data/share + data/script also accepted).
if ! { [ -d "$ROOT/share" ] && [ -d "$ROOT/script" ]; } && \
   ! { [ -d "$ROOT/data/share" ] && [ -d "$ROOT/data/script" ]; }; then
    echo
    echo "  The game data folders \"share\" and \"script\" were not found."
    echo "  Copy them from the client's data folder into the server's root directory:"
    echo
    echo "    $ROOT/share"
    echo "    $ROOT/script"
    echo
    echo "  then run this script again."
    echo
    exit 1
fi

PY=""
for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
        PY="$c"; break
    fi
done
if [ -z "$PY" ]; then
    echo
    echo "  Python 3 was not found. Install it (for example: sudo apt install python3) and run this script again."
    echo
    exit 1
fi

cd "$SERVER" || exit 1
echo "Starting 2Moons server from $SERVER"
echo "Login 127.0.0.1:17880  Game 127.0.0.1:15005  Control panel http://127.0.0.1:8080"
echo
exec "$PY" -u run_server.py
