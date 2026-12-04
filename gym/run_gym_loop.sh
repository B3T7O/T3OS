#!/usr/bin/env bash
# T3OS - Lanzador del Bucle del gimnasio (idempotente)
# Uso:   nohup gym/run_gym_loop.sh >/dev/null 2>&1 &
# Si ya hay un bucle vivo, no arranca otro.
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.." || exit 1
mkdir -p gym/logs gym/state
PIDF="gym/state/loop.pid"
if [ -f "$PIDF" ]; then
    OPID="$(cat "$PIDF" 2>/dev/null)"
    if [ -n "$OPID" ] && kill -0 "$OPID" 2>/dev/null; then
        echo "Bucle ya activo (pid $OPID)"
        exit 0
    fi
fi
PY="$PWD/venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3)"
echo "[$(date '+%F %T')] lanzando bucle con $PY"
exec "$PY" -u gym/loop_main.py >> gym/logs/gym_loop.log 2>&1
