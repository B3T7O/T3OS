#!/usr/bin/env bash
# Fase 0.5 — Enjambre, shares y actuadores existentes
set -u
cd "$(dirname "$0")/.."

echo "=== A. FEEDS DEL ENJAMBRE (rutas reales) ==="
for f in data/processed/bridge_decisions.jsonl data/processed/ai_bridge_log.jsonl \
         data/processed/inkling_recommendations.jsonl gym/state/twin_feed.jsonl; do
  echo "--- $f ---"
  if [ -f "$f" ]; then wc -l "$f"; echo "[head]"; head -2 "$f"; echo "[tail]"; tail -2 "$f"; else echo "NO EXISTE"; fi
done

echo; echo "=== B. LOGS ACTIVOS ==="
for f in logs/lite_proxy.log logs/perfect_shares_recorder.log logs/overclock_watchdog.log \
         logs/bitaxe_control.log logs/shadow_evaluator.log; do
  echo "--- $f (últimas 5) ---"
  [ -f "$f" ] && tail -5 "$f" || echo "NO EXISTE"
done

echo; echo "=== C. PROCESOS VIVOS ==="
ps aux | grep -E "proxy|watchdog|guardian|bridge|recorder|collector" | grep -v grep || echo "ninguno"

echo; echo "=== D. PROXY RUST ==="
wc -l rust_stratum_proxy/src/main.rs 2>/dev/null
grep -n -E "submit|share|TcpStream|connect|job_id|difficulty" rust_stratum_proxy/src/main.rs 2>/dev/null | head -25
echo "--- Cargo.toml ---"
cat rust_stratum_proxy/Cargo.toml 2>/dev/null

echo; echo "=== E. ACTUADORES: quién cambia frecuencia/voltaje ==="
head -40 bitaxe_guardian.py 2>/dev/null
grep -rn -E "frequency|coreVoltage|/api/system" --include="*.py" . 2>/dev/null \
  | grep -v ".venv\|venv/\|backup\|__pycache__" | head -20

echo; echo "=== F. IP DEL BITAXE (sin exponer secretos) ==="
grep -rhoE "http://([0-9]{1,3}\.){3}[0-9]{1,3}" --include="*.py" --include="*.json" \
  --include="*.sh" --include="*.yaml" . 2>/dev/null | grep -v "127.0.0.1\|0.0.0.0" | sort | uniq -c | sort -rn | head
grep -E "^BITAXE|^IP|^POOL" .env 2>/dev/null | sed 's/=.*/=<oculta>/'

echo; echo "=== G. FUENTES DEL RECORDER Y WATCHDOG ==="
find . -iname "*perfect_shares*" -not -path "*/logs/*" -not -path "*/.git/*" | head -5
find . \( -iname "*overclock*" -o -iname "*watchdog*" \) -name "*.py" \
  -not -path "*/.venv*" -not -path "*/venv/*" -not -path "*/.git/*" | head -5

echo; echo "=== H. AI BRIDGE ==="
ls src/aibridge/ 2>/dev/null
