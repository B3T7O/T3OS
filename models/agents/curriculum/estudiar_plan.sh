#!/usr/bin/env bash
cd /home/hp_lapto1234/T3OS
PY=.venv_sandbox/bin/python
CUR=models/agents/curriculum
LOCK=$CUR/plan.lock
while true; do
  MOD=$(flock $LOCK bash -c "grep -m1 '^- \[ \]' $CUR/plan_estudios.md" | sed 's/^- \[ \] //; s/:.*//')
  if [ -z "$MOD" ]; then echo "[$(date '+%F %T')] plan completo, en espera" >> $CUR/logs/motor.log; sleep 300; continue; fi
  if ! grep -q "\"$MOD\"" $CUR/motor.py; then
    echo "[$(date '+%F %T')] $MOD s/d (sin implementacion, no se marca falso)" >> $CUR/logs/motor.log
    flock $LOCK sed -i "0,/- \[ \] $MOD/s||- [s] $MOD (s/d: pendiente de implementar)|" $CUR/plan_estudios.md
    continue
  fi
  echo "[$(date '+%F %T')] estudiando $MOD" >> $CUR/logs/motor.log
  if $PY $CUR/motor.py "$MOD" > $CUR/logs/${MOD}.json 2>&1; then
    flock $LOCK sed -i "0,/- \[ \] $MOD/s||- [x] $MOD (conf 1.0, auditor OK)|" $CUR/plan_estudios.md
    echo "[$(date '+%F %T')] $MOD completado (auditor OK)" >> $CUR/logs/motor.log
  else
    echo "[$(date '+%F %T')] $MOD fallo auditoria, queda pendiente" >> $CUR/logs/motor.log
    sleep 60
  fi
done
