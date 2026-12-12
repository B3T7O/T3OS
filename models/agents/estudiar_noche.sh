#!/usr/bin/env bash
cd /home/hp_lapto1234/T3OS
TS=$(date +%Y%m%d_%H%M)
DIA=$(date +%F)
mkdir -p models/agents/diario/$DIA
.venv_sandbox/bin/python models/agents/matematico/estudio.py    > models/agents/diario/$DIA/matematico_$TS.json 2>&1
.venv_sandbox/bin/python models/agents/evolucionador/estudio.py > models/agents/diario/$DIA/evolucionador_$TS.json 2>&1
.venv_sandbox/bin/python models/agents/auditor/estudio.py       > models/agents/diario/$DIA/auditor_$TS.json 2>&1
echo "[$(date '+%F %T')] estudio OK" >> models/agents/diario/estudio.log
