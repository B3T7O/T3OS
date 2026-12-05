#!/bin/bash
# VERIFICACIÓN COMPLETA T3OS v2.0
# Uso: ./verificar_t3os_v2.sh

echo "=========================================="
echo "🔍 VERIFICACIÓN COMPLETA T3OS"
echo "=========================================="
echo ""

# 1. ESTADO DEL SISTEMA
echo "🖥️ ESTADO DEL SISTEMA"
echo "   RAM Libre: $(free -h | awk '/^Mem:/ {print $7}')"
echo "   CPU Load: $(uptime | awk -F'load average:' '{print $2}')"
echo "   Disco: $(df -h . | awk 'NR==2 {print $4 " libre de " $2}')"
echo ""

# 2. GIMNASIO Y GEMELO
echo "🧠 GIMNASIO Y GEMELO"
if pgrep -f "gym_loop.sh" > /dev/null; then
    echo "   ✅ Bucle activo (PID: $(pgrep -f 'gym_loop.sh' | head -1))"
    echo "   📊 Muestras: $(wc -l < gym/data/ultimate_nutrition.jsonl)"
    echo "   🎯 Última precisión: $(grep 'Precisión' gym/data/gym_train.log | tail -1 | awk '{print $NF}')"
    echo "   🧠 Profundidad: $(grep 'Profundidad' gym/data/gym_train.log | tail -1 | awk -F'|' '{print $1}' | awk '{print $NF}')"
else
    echo "   ❌ Bucle INACTIVO"
fi
echo ""

# 3. AI BRIDGE
echo "🌉 AI BRIDGE"
if [ -f data/processed/bridge_decisions.jsonl ]; then
    echo "   📝 Decisiones: $(wc -l < data/processed/bridge_decisions.jsonl)"
    LAST_DECISION=$(tail -1 data/processed/bridge_decisions.jsonl | python3 -c "import sys,json; d=json.load(sys.stdin); print(f'{d.get(\"mood\",\"?\")} | Error: {d.get(\"error\",0):.2f}% | Eficiencia: {d.get(\"efficiency_score\",0):.2f} GH/W')" 2>/dev/null || echo "Error leyendo")
    echo "   🎭 Última: $LAST_DECISION"
else
    echo "   ❌ Sin decisiones registradas"
fi
echo ""

# 4. SEGURIDAD Y ANOMALÍAS
echo "🛡️ SEGURIDAD"
if [ -f data/processed/anomaly_autoencoder.json ]; then
    THRESHOLD=$(python3 -c "import json; print(json.load(open('data/processed/anomaly_autoencoder.json')).get('threshold',0))" 2>/dev/null || echo "?")
    ALERTS=$(wc -l < data/processed/anomaly_alerts.jsonl 2>/dev/null || echo "0")
    echo "   🔍 Umbral anomalía: $THRESHOLD"
    echo "   🚨 Alertas totales: $ALERTS"
else
    echo "   ⚠️ Autoencoder no configurado"
fi
echo ""

# 5. WALLET Y MINERÍA
echo "💰 WALLET Y MINERÍA"
WALLET_FILE="data/config/wallet.txt"
if [ -f "$WALLET_FILE" ]; then
    WALLET=$(cat "$WALLET_FILE" | head -1)
    echo "   📍 Wallet: ${WALLET:0:10}...${WALLET: -6}"
    
    # Consultar balance vía API pública de mempool.space
    BALANCE=$(curl -s "https://mempool.space/api/address/$WALLET" | python3 -c "import sys,json; d=json.load(sys.stdin); print(f'{d.get(\"chain_stats\",{}).get(\"funded_txo_sum\",0)/1e8:.8f} BTC')" 2>/dev/null || echo "Error consultando")
    echo "   💵 Balance: $BALANCE"
else
    echo "   ❌ Wallet no configurada"
fi
echo ""

# 6. RED Y CRIPTO
echo "🔐 RED Y CRIPTO"
if [ -f data/processed/network_context.json ]; then
    BLOCK=$(python3 -c "import json; print(json.load(open('data/processed/network_context.json')).get('block_height',0))" 2>/dev/null || echo "?")
    echo "   🧱 Bloque actual: #$BLOCK"
fi
if [ -f data/audit/crypto_audit.json ]; then
    MERKLE=$(python3 -c "import json; d=json.load(open('data/audit/crypto_audit.json')); print(d.get('merkle_root','?')[:16]+'...')" 2>/dev/null || echo "?")
    echo "   🔗 Merkle Root: $MERKLE"
fi
echo ""

# 7. PROCESOS CRÍTICOS
echo "⚙️ PROCESOS CRÍTICOS"
for proc in "bmminer" "cgminer" "teos-proxy"; do
    if pgrep -f "$proc" > /dev/null; then
        echo "   ✅ $proc activo"
    else
        echo "   ⚠️ $proc inactivo"
    fi
done
echo ""

echo "=========================================="
echo "✅ Verificación completada: $(date)"
echo "=========================================="
