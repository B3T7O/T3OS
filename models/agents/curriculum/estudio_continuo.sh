#!/bin/bash
# ESTUDIO CONTINUO T3OS — 24/7. Cada 30 min: estudia todo lo pendiente que exista.
cd /home/hp_lapto1234/T3OS
while true; do
  echo "[$(date -Iseconds)] === ciclo iniciado ===" >> models/agents/diario/curriculum/continuo.log
  .venv_sandbox/bin/python models/agents/curriculum/auto_estudio.py >> models/agents/diario/curriculum/continuo.log 2>&1
  echo "[$(date -Iseconds)] === ciclo terminado ===" >> models/agents/diario/curriculum/continuo.log
  sleep 1800
done
