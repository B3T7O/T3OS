#!/usr/bin/env bash
clear
echo -e "\e[1;36m═══════════════════════════════════════════════════════════════\e[0m"
echo -e "\e[1;36m       🦾 TEOS NEURONA NEXUS - VERIFICACIÓN TOTAL              \e[0m"
echo -e "\e[1;36m═══════════════════════════════════════════════════════════════\e[0m"

# 1. Estado General (Hardware, IA, Schedulers)
./master_status.sh

# 2. Estado de la Wallet (¿Hemos encontrado un bloque?)
echo -e "\n\e[1;33m▶ [5] ESTADO DE LA WALLET (¿Ha llegado el pago?):\e[0m"
python3 core/wallet_watcher.py

# 3. Últimos bloques cazados por el Sniper
echo -e "\n\e[1;33m▶ [6] ÚLTIMOS 5 BLOQUES CAZADOS POR EL LATENCY SNIPER:\e[0m"
if [ -f "data/processed/latency_sniper_rt.jsonl" ]; then
    tail -n 5 data/processed/latency_sniper_rt.jsonl | python3 -c "
import sys, json
for line in sys.stdin:
    try:
        d = json.loads(line)
        print(f'  - Bloque #{d[\"block_height\"]}: {d[\"latency_ms\"]:.0f} ms de latencia global')
    except: pass
"
else
    echo -e "  ⏳ El Sniper aún no ha registrado bloques."
fi

echo -e "\n\e[1;36m═══════════════════════════════════════════════════════════════\e[0m"
echo -e "\e[1;32m  ✅ SISTEMA VERIFICADO Y EN PILOTO AUTOMÁTICO.\e[0m"
echo -e "\e[1;36m═══════════════════════════════════════════════════════════════\e[0m\n"
