#!/bin/bash
echo "🛡️ Auto-Healer de T3OS iniciado. Vigilando procesos..."
while true; do
    # AI Bridge
    if ! pgrep -f "core/bitaxe_control.py" > /dev/null; then
        echo "[$(date +%H:%M:%S)] Reiniciando AI Bridge..."
        python3 core/bitaxe_control.py --apply --predictive >> logs/bitaxe_control.log 2>&1 &
    fi
    
    # Gemelo Digital
    if ! pgrep -f "tools/shadow_evaluator.py" > /dev/null; then
        echo "[$(date +%H:%M:%S)] Reiniciando Gemelo Digital..."
        python3 tools/shadow_evaluator.py >> logs/shadow_evaluator.log 2>&1 &
    fi
    
    # Watchdog
    if ! pgrep -f "tools/overclock_watchdog.py" > /dev/null; then
        echo "[$(date +%H:%M:%S)] Reiniciando Watchdog..."
        python3 tools/overclock_watchdog.py >> logs/overclock_watchdog.log 2>&1 &
    fi
    
    # Perfect Shares Recorder
    if ! pgrep -f "tools/perfect_shares_recorder.py" > /dev/null; then
        echo "[$(date +%H:%M:%S)] Reiniciando Perfect Shares Recorder..."
        python3 tools/perfect_shares_recorder.py >> logs/perfect_shares_recorder.log 2>&1 &
    fi
    
    sleep 60
done
