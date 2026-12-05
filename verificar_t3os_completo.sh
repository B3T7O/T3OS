#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# 🦾 T3OS - REPORTE COMPLETO UNIFICADO v3.0
# Combina: Hardware, IA, Cripto, Seguridad, Wallet, Latencia
# ═══════════════════════════════════════════════════════════════

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║       🦾 T3OS - REPORTE COMPLETO UNIFICADO                  ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

# ▶ [1] HARDWARE Y MINERÍA
echo "▶ [1] HARDWARE (Iron Man):"
if command -v curl &> /dev/null; then
    BITAXE_INFO=$(curl -s --connect-timeout 2 "http://192.168.18.45/api/system/info" 2>/dev/null)
    if [ -n "$BITAXE_INFO" ]; then
        FREQ=$(echo $BITAXE_INFO | python3 -c "import sys,json; print(json.load(sys.stdin).get('frequency', '?'))" 2>/dev/null)
        HASHRATE=$(echo $BITAXE_INFO | python3 -c "import sys,json; print(json.load(sys.stdin).get('hashRate', '?'))" 2>/dev/null)
        ERROR=$(echo $BITAXE_INFO | python3 -c "import sys,json; print(json.load(sys.stdin).get('errorPercentage', '?'))" 2>/dev/null)
        TEMP=$(echo $BITAXE_INFO | python3 -c "import sys,json; print(json.load(sys.stdin).get('temp', '?'))" 2>/dev/null)
        VRM=$(echo $BITAXE_INFO | python3 -c "import sys,json; print(json.load(sys.stdin).get('vrTemp', '?'))" 2>/dev/null)
        
        echo "   Frecuencia:  $FREQ MHz"
        echo "   Hashrate:    $HASHRATE GH/s"
        echo "   Error Rate:  $ERROR%"
        echo "   Temp:        ASIC ${TEMP}°C | VRM ${VRM}°C"
    else
        echo "   ⚠️ No se pudo conectar al Bitaxe"
    fi
fi
echo ""

# ▶ [2] GIMNASIO Y GEMELO (INKLING)
echo "▶ [2] GIMNASIO Y GEMELO (IA):"
if [ -f gym/data/ultimate_nutrition.jsonl ]; then
    MUESTRAS=$(wc -l < gym/data/ultimate_nutrition.jsonl)
    echo "   📊 Muestras acumuladas: $MUESTRAS"
fi

if [ -f gym/data/gym_train.log ]; then
    PRECISION=$(grep "Precisión" gym/data/gym_train.log | tail -1 | awk '{print $NF}')
    PROFUNDIDAD=$(grep "Profundidad" gym/data/gym_train.log | tail -1 | sed 's/.*: //' | sed 's/ |.*//')
    echo "   🎯 Última precisión: $PRECISION"
    echo "   🧠 Modo de razonamiento: $PROFUNDIDAD"
fi

# T3OS-ECG-INTEGRADO: estado del bucle (original o nuevo)
if pgrep -f "gym_loop.sh" > /dev/null; then
    echo "   ✅ Bucle original activo (PID: $(pgrep -f 'gym_loop.sh' | head -1))"
fi
python3 -c "import sys; sys.path.insert(0,'gym'); import bot_sections as b; print('   ' + b.linea_gym_extra().strip())" 2>/dev/null || echo "   ❌ Bucle INACTIVO"
echo ""

# ▶ [3] AI BRIDGE Y EFICIENCIA
echo "▶ [3] AI BRIDGE (Filosofía Adam Smith):"
if [ -f data/processed/bridge_decisions.jsonl ]; then
    DECISIONES=$(wc -l < data/processed/bridge_decisions.jsonl)
    echo "   📝 Decisiones totales: $DECISIONES"
    
    ULTIMA=$(tail -1 data/processed/bridge_decisions.jsonl | python3 -c "
import sys,json
try:
    d=json.load(sys.stdin)
    print(f'   🎭 Humor: {d.get(\"mood\",\"?\")} | Error: {d.get(\"error\",0):.2f}% | Eficiencia: {d.get(\"efficiency_score\",0):.2f} GH/W')
except: print('   ⚠️ Error leyendo última decisión')
" 2>/dev/null)
    echo "$ULTIMA"
fi
echo ""

# ▶ [4] SEGURIDAD (AUTOENCODER DÍA CERO)
echo "▶ [4] SEGURIDAD (Detección Día Cero):"
if [ -f data/processed/anomaly_autoencoder.json ]; then
    UMBRAL=$(python3 -c "import json; print(f'{json.load(open(\"data/processed/anomaly_autoencoder.json\")).get(\"threshold\",0):.4f}')" 2>/dev/null)
    echo "   🔍 Umbral de anomalía: $UMBRAL"
fi

if [ -f data/processed/anomaly_alerts.jsonl ]; then
    ALERTAS=$(wc -l < data/processed/anomaly_alerts.jsonl)
    if [ "$ALERTAS" -eq 0 ]; then
        echo "   🟢 Sin amenazas detectadas"
    else
        echo "   🚨 Alertas totales: $ALERTAS"
        echo "   Última alerta:"
        tail -1 data/processed/anomaly_alerts.jsonl | python3 -c "
import sys,json
try:
    d=json.load(sys.stdin)
    print(f'      - Error: {d.get(\"error\",0):.4f} | Severidad: {d.get(\"severity\",\"?\")}')
except: pass
" 2>/dev/null
    fi
fi
echo ""

# ▶ [5] WALLET Y MINERÍA
echo "▶ [5] WALLET Y MINERÍA:"
WALLET_FILE=""
for f in "data/config/wallet.txt" "config/wallet.txt" "wallet.txt"; do
    if [ -f "$f" ]; then
        WALLET_FILE="$f"
        break
    fi
done

if [ -n "$WALLET_FILE" ]; then
    WALLET=$(head -1 "$WALLET_FILE" | tr -d '[:space:]')
    echo "   📍 Wallet: ${WALLET:0:15}...${WALLET: -8}"
    
    # Consultar balance
    BALANCE=$(curl -s "https://mempool.space/api/address/$WALLET" 2>/dev/null | python3 -c "
import sys,json
try:
    d=json.load(sys.stdin)
    confirmed = d.get('chain_stats',{}).get('funded_txo_sum',0) / 1e8
    pending = d.get('mempool_stats',{}).get('funded_txo_sum',0) / 1e8
    txs = d.get('chain_stats',{}).get('tx_count',0)
    print(f'💰 Saldo confirmado: {confirmed:.8f} BTC')
    print(f'⏳ Saldo pendiente: {pending:.8f} BTC')
    print(f'📊 Total transacciones: {txs}')
except: print('   ⚠️ Error consultando balance')
" 2>/dev/null)
    echo "   $BALANCE"
else
    echo "   ❌ Wallet no configurada"
fi
echo ""

# ▶ [6] RED Y CRIPTO
echo "▶ [6] RED Y CRIPTO:"
if [ -f data/processed/network_context.json ]; then
    python3 -c "
import json
d = json.load(open('data/processed/network_context.json'))
# Intentar diferentes claves para el bloque
bloque = d.get('block_height') or d.get('recent_blocks', {}).get('count', '?')
mempool = d.get('mempool', {})
tx_count = mempool.get('tx_count', '?')
congestion = mempool.get('congestion', '?')
fees = d.get('fees', {})
fastest = fees.get('fastest', '?')
print(f'   🧱 Bloque actual: #{bloque}')
print(f'   📊 Mempool: {tx_count} txs | Congestión: {congestion}')
print(f'   💰 Fee más rápida: {fastest} sat/vB')
" 2>/dev/null
fi

if [ -f data/audit/crypto_audit.json ]; then
    python3 -c "
import json
d = json.load(open('data/audit/crypto_audit.json'))
# Leer las claves reales que existen
bloque = d.get('bitcoin_block_height', '?')
txs = d.get('local_transactions', '?')
merkle = d.get('local_merkle_root', '?')
ecdsa = d.get('ecdsa_valid', '?')
print(f'   🧱 Bloque auditado: #{bloque}')
print(f'   🔐 Transacciones validadas: {txs}')
print(f'   🔗 Merkle Root: {merkle[:20]}...')
print(f'   ✅ ECDSA válido: {ecdsa}')
" 2>/dev/null
fi
echo ""

# ▶ [7] LATENCY SNIPER
echo "▶ [7] LATENCY SNIPER (Últimos 5 bloques):"
if [ -f data/processed/latency_sniper_rt.jsonl ]; then
    tail -5 data/processed/latency_sniper_rt.jsonl | python3 -c "
import sys,json
for line in sys.stdin:
    try:
        d=json.loads(line.strip())
        bloque = d.get('block_height','?')
        latencia = d.get('latency_ms', d.get('rtt', '?'))
        print(f'   - Bloque #{bloque}: {latencia} ms de latencia global')
    except: pass
" 2>/dev/null
fi
echo ""

# ▶ [8] BITCOIN ECG (T3OS-ECG-INTEGRADO)
echo "▶ [8] BITCOIN ECG (MONITOR EN VIVO):"
python3 -c "import sys; sys.path.insert(0,'gym'); import bot_sections as b; L=[l for l in b.seccion_ecg().splitlines() if l.strip()]; print('\n'.join('   '+l for l in L[1:]))" 2>/dev/null || echo "   ⚠️ ECG no disponible"
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "✅ SISTEMA VERIFICADO: $(date)"
echo "═══════════════════════════════════════════════════════════════"
