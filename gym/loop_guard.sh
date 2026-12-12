#!/bin/bash
# T3OS - guardia doble (lo llama el cron cada 5 minutos, NO se toca el crontab).
# Revive los dos procesos si estan caidos: escritor del gimnasio + oyente del bot.
# Encaja EXACTO con la linea de crontab ya instalada:
#   */5 * * * * /bin/bash $HOME/T3OS/gym/loop_guard.sh >> $HOME/T3OS/gym/logs/loop_guard.log 2>&1
cd "$HOME/T3OS" || exit 1
mkdir -p gym/logs gym/state
# 1) escritor del gimnasio
if pgrep -f "gym/gym_loop.py" >/dev/null 2>&1; then
  echo "[$(date '+%F %T')] bucle vivo (pid $(pgrep -f gym/gym_loop.py | head -1))"
else
  echo "[$(date '+%F %T')] bucle CAIDO - reviviendo..."
  nohup bash gym/run_gym_loop.sh >> gym/logs/gym_loop.log 2>&1 &
fi
# 2) oyente del bot
if pgrep -f "tools/bot_listener.py" >/dev/null 2>&1; then
  echo "[$(date '+%F %T')] oyente vivo (pid $(pgrep -f tools/bot_listener.py | head -1))"
else
  echo "[$(date '+%F %T')] oyente CAIDO - reviviendo..."
# bot movido a systemd (t3os-bot-listener) — no relanzar >> gym/logs/bot_listener.log 2>&1 &
fi
