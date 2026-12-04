#!/usr/bin/env bash
# T3OS - Guardian del Bucle (cron cada 5 min)
# Revive el bucle si murio, o lo reinicia si se colgo (heartbeat > 400 s).
cd "$HOME/T3OS" 2>/dev/null || exit 0
PIDF="$HOME/T3OS/gym/state/loop.pid"
HB="$HOME/T3OS/gym/state/heartbeat"
alive=0
P=""
if [ -f "$PIDF" ]; then
    P="$(cat "$PIDF" 2>/dev/null)"
    [ -n "$P" ] && kill -0 "$P" 2>/dev/null && alive=1
fi
AGE=999999
if [ -f "$HB" ]; then
    AGE=$(( $(date +%s) - $(stat -c %Y "$HB" 2>/dev/null || echo 0) ))
fi
if [ "$alive" = "1" ] && [ "$AGE" -gt 400 ]; then
    echo "[$(date '+%F %T')] heartbeat viejo (${AGE}s) -> reinicio forzado de pid $P"
    kill "$P" 2>/dev/null
    sleep 2
    kill -9 "$P" 2>/dev/null
    alive=0
fi
if [ "$alive" = "0" ]; then
    echo "[$(date '+%F %T')] bucle no esta corriendo -> reviviendo"
    nohup bash "$HOME/T3OS/gym/run_gym_loop.sh" >/dev/null 2>&1 &
fi
