#!/bin/bash
# T3OS - lanzador del bucle del gimnasio (lo llama nohup o loop_guard.sh)
cd "$HOME/T3OS" || exit 1
mkdir -p gym/logs gym/state
# guardia anti-duplicados: nunca dos escritores a la vez
if pgrep -f "gym/gym_loop.py" >/dev/null 2>&1; then
  echo "[$(date '+%F %T')] ya hay un bucle vivo (pid $(pgrep -f gym/gym_loop.py | head -1)) - no lanzo otro"
  exit 0
fi
exec python3 gym/gym_loop.py >> gym/logs/gym_loop.log 2>&1
