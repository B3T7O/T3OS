#!/bin/bash

echo "=========================================="
echo "🔍 VERIFICACIÓN DEL SISTEMA T3OS"
echo "=========================================="
echo ""

# 1. Verificar procesos principales
echo "📊 PROCESOS ACTIVOS:"
ps aux | grep -E "core.scheduler" | grep -v grep | awk '{printf "  PID: %-8s | RAM: %6.1f MB | %s\n", $2, $6/1024, $11" "$12" "$13}'
echo ""

# 2. Verificar que los archivos de datos se están actualizando
echo "📁 ARCHIVOS DE DATOS (última modificación):"
ls -lh --time-style=long-iso data/processed/*.jsonl 2>/dev/null | awk '{print "  " $6 " " $7 " | " $5 " | " $9}' | tail -5
echo ""

# 3. Verificar tamaño de archivos críticos
echo "💾 TAMAÑO DE ARCHIVOS CRÍTICOS:"
ls -lh data/raw/bitaxe_samples.marked.jsonl 2>/dev/null | awk '{print "  Histórico RAW: " $5}'
ls -lh data/processed/learning_outcomes_v2.jsonl 2>/dev/null | awk '{print "  Outcomes V2:   " $5}'
echo ""

# 4. Contar líneas en archivos principales
echo "📈 ESTADÍSTICAS DE DATOS:"
echo "  Muestras en RAW: $(wc -l < data/raw/bitaxe_samples.marked.jsonl 2>/dev/null || echo '0')"
echo "  Predicciones V2: $(wc -l < data/processed/learning_predictions_v2.jsonl 2>/dev/null || echo '0')"
echo "  Resultados V2:   $(wc -l < data/processed/learning_outcomes_v2.jsonl 2>/dev/null || echo '0')"
echo ""

# 5. Verificar memoria total del sistema
echo "🖥️  MEMORIA DEL SISTEMA:"
free -h | awk '/^Mem:/ {printf "  Total: %s | Usada: %s | Libre: %s\n", $2, $3, $4}'
echo ""

# 6. Verificar uptime del scheduler principal
echo "⏱️  UPTIME DEL SCHEDULER:"
ps -eo pid,etime,args | grep "python3 -u -m core.scheduler$" | grep -v grep | awk '{print "  PID " $1 " corriendo por: " $2}'
echo ""

# 7. Verificar últimos logs (últimos 5 minutos)
echo "📋 ÚLTIMAS ACTIVIDADES (últimos 5 min):"
if [ -f data/processed/analysis_history.jsonl ]; then
    tail -1 data/processed/analysis_history.jsonl | python3 -c "import sys, json; d=json.load(sys.stdin); print('  Último análisis: ' + d.get('analysis_time', 'N/A'))" 2>/dev/null || echo "  No se pudo leer el último análisis"
fi
echo ""

echo "=========================================="
echo "✅ Verificación completada"
echo "=========================================="
