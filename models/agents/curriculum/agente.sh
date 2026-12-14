#!/bin/bash
ID=$1
DIR=~/T3OS/models/agents/curriculum
PLAN=$DIR/plan_estudios.md
MEM=$DIR/memoria/memoria_$ID.md
LOG=$DIR/logs/agente_$ID.log
LOCK=$DIR/plan.lock
log(){ echo "[$(date '+%F %T')][AG-$ID] $1" >> "$LOG"; }
log "Agente $ID iniciado."
while true; do
  MODULO=$(flock "$LOCK" bash -c "grep -m1 '^- \[ \]' $PLAN" | sed 's/^- \[ \] //; s/:.*//')
  if [ -z "$MODULO" ]; then log "Plan completo. Esperando..."; sleep 120; continue; fi
  flock "$LOCK" sed -i "0,/- \[ \] $MODULO/s//- [~] $MODULO (AG-$ID)/" "$PLAN"
  log "Estudiando: $MODULO"
  curl -s "https://huggingface.co/api/models?search=${MODULO//_/+}&limit=5" -o "$DIR/notas/${MODULO}_hf.json"
  curl -s "https://huggingface.co/api/datasets?search=${MODULO//_/+}&limit=5" -o "$DIR/notas/${MODULO}_hf_data.json"
  log "Fuentes HuggingFace guardadas."
  echo "## $MODULO — AG-$ID — $(date '+%F %T')" >> "$MEM"
  flock "$LOCK" sed -i "s/- \[~\] $MODULO (AG-$ID)/- [x] $MODULO (AG-$ID)/" "$PLAN"
  log "Completado: $MODULO"
done
