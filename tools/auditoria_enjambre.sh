#!/usr/bin/env bash
# Auditoría General del Enjambre T3OS — Recolección de evidencia (Bloques 1-5)
set -u
cd "$(dirname "$0")/.."

echo "=== B1. PROCESOS VIVOS (pid cpu% mem% uptime comando) ==="
ps -eo pid,pcpu,pmem,etime,args --sort=-pcpu | grep -E "python3|rust_stratum" | grep -v grep | head -20

echo ""
echo "=== B1b. SYSTEMD / CRON (¿sobrevive a un reinicio de Windows?) ==="
systemctl list-units --type=service --state=running 2>/dev/null | grep -iE "teos|bitaxe|fluid|proxy|watch|collector" || echo "(nada del enjambre en systemd)"
echo "--- cron ---"
crontab -l 2>/dev/null | grep -v "^#" | head -10 || echo "(sin crontab)"

echo ""
echo "=== B2. INVENTARIO DE FEEDS JSONL (top 30 por líneas) ==="
find data/processed gym/state logs -name "*.jsonl" 2>/dev/null | while read -r f; do
  printf "%9s líneas  %s  %s\n" "$(wc -l < "$f")" "$(date -r "$f" '+%d-%m %H:%M')" "$f"
done | sort -rn | head -30

echo ""
echo "=== B2b. ¿QUIÉN LEE CADA FEED? (código vivo) ==="
for feed in bridge_decisions ai_bridge_log inkling_recommendations twin_feed fluid_viscosidad fluid_feed proxy_events perfect_shares; do
  lectores=$(grep -rln "$feed" --include="*.py" core/ tools/ gym/ src/ 2>/dev/null | grep -v __pycache__ | tr '\n' ' ')
  if [ -n "$lectores" ]; then echo "  $feed -> $lectores"; else echo "  $feed -> NADIE LO LEE"; fi
done

echo ""
echo "=== B3. COMPONENTES ML: V4 / MoE / MLP (¿cierran el lazo o son decorativos?) ==="
grep -rn -E "class (V4|MoE|MLP)|def .*(v4|moe|mlp)|V4:|MoE:|MLP:" --include="*.py" tools/ core/ gym/ src/ 2>/dev/null | grep -v __pycache__ | head -15

echo ""
echo "=== B4. CADENA DE MANDO: quién ESCRIBE frecuencia/voltaje ==="
grep -rn -E "api/system[^/]|set_frequency|coreVoltage" --include="*.py" core/ tools/ gym/ src/ 2>/dev/null | grep -v __pycache__ | grep -v "system/info" | head -12

echo ""
echo "=== B5. PESO DE LOGS (¿rotación necesaria?) ==="
du -sh logs/ data/processed/ gym/state/ 2>/dev/null
ls -S logs/ 2>/dev/null | head -6
