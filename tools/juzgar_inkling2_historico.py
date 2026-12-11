#!/usr/bin/env python3
"""
⚖️ JUICIO HISTÓRICO DE INKLING 2 (Canal B)
Compara el error real (health log) 30 min antes vs 30 min después
de cada decisión firmada "TEOSv2 (Inkling2)".
Criterio: REDUCE es acierto si el error bajó; INCREASE si no empeoró (+0.3 tolerancia).
Caveat: la reversión a la media puede favorecer a REDUCE — veredicto indicativo, no definitivo.
"""
import json, statistics
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
BRIDGE = ROOT / "data/processed/ai_bridge_log.jsonl"
HEALTH = ROOT / "data/processed/bitaxe_health_log.jsonl"

def parse_ts(v):
    try: return datetime.fromisoformat(str(v))
    except Exception: return None

def main():
    decisions = []
    for l in BRIDGE.read_text(errors="ignore").splitlines():
        try:
            d = json.loads(l)
            if "Inkling2" in str(d.get("reason", "")):
                ts = parse_ts(d.get("timestamp"))
                if ts: decisions.append((ts, d.get("reason", "")))
        except Exception: pass
    decisions.sort()
    print(f"📋 Decisiones firmadas por Inkling 2: {len(decisions)}")

    health = []
    for l in HEALTH.read_text(errors="ignore").splitlines():
        try:
            d = json.loads(l)
            ts = parse_ts(d.get("timestamp"))
            if ts and isinstance(d.get("error_pct"), (int, float)):
                health.append((ts, d["error_pct"]))
        except Exception: pass
    health.sort()
    if not health:
        print("❌ Sin health log — no hay contra qué juzgar."); return
    print(f"📋 Health log: {len(health)} entradas ({health[0][0]:%m-%d} → {health[-1][0]:%m-%d})\n")

    def err_window(t, lo, hi):
        vals = [e for ts, e in health if lo*60 <= (ts - t).total_seconds() <= hi*60]
        return statistics.mean(vals) if len(vals) >= 3 else None

    judged = []
    for ts, reason in decisions:
        before = err_window(ts, -30, 0)
        after = err_window(ts, 5, 35)
        if before is None or after is None: continue
        r = reason.lower()
        kind = "SUBIO" if "aumenta" in r else ("BAJO" if "reduce" in r else "?")
        judged.append((ts, kind, before, after))

    print(f"📋 Juzgables (error real antes y después): {len(judged)} de {len(decisions)}")
    if not judged:
        print("   (las decisiones son anteriores al inicio del health log → pasado juzgable solo parcialmente)")
        return

    print("\n── Cada decisión (error 30min antes → 30min después) ──")
    for ts, kind, b, a in judged:
        delta = a - b
        if kind == "BAJO":   ok = delta < 0
        elif kind == "SUBIO": ok = delta <= 0.3
        else: continue
        print(f"   {ts:%m-%d %H:%M} {kind:6s} err {b:.2f}% → {a:.2f}% (Δ{delta:+.2f}) {'✅' if ok else '❌'}")

    downs = [(b, a) for _, k, b, a in judged if k == "BAJO"]
    ups   = [(b, a) for _, k, b, a in judged if k == "SUBIO"]
    print("\n═══ VEREDICTO HISTÓRICO ═══")
    if downs:
        g = sum(1 for b, a in downs if a < b)
        print(f"   REDUCE:    {g}/{len(downs)} bajaron el error")
    if ups:
        g = sum(1 for b, a in ups if a <= b + 0.3)
        print(f"   INCREASE:  {g}/{len(ups)} no empeoraron el error")
    if not downs and not ups:
        print("   (sin decisiones de cambio juzgables)")

if __name__ == "__main__":
    main()
