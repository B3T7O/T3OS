#!/usr/bin/env python3
"""
⚖️ JUICIO DE INKLING v1 (aproximado)
Las recs viejas no tienen timestamp → reconstrucción:
  - Se cuenta la cadena continua de ciclos recientes (~5-6 min) desde gym_progress.log
  - Las últimas K recs se alinean a esos ciclos (1 rec por ciclo)
  - Cada predicción se empareja con el error real (health log) más cercano a T+5min
Líneas base a vencer: persistencia (último error real) y media fija.
⚠️ Veredicto PRELIMINAR. El definitivo llega en 48h con recs instrumentadas.
"""
import json, statistics
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "data/processed/inkling_recommendations.jsonl"
HEALTH = ROOT / "data/processed/bitaxe_health_log.jsonl"
PROGRESS = ROOT / "gym/data/gym_progress.log"

def parse_ts(v):
    try: return datetime.fromisoformat(str(v))
    except Exception: return None

def contar_ciclos_recientes():
    if not PROGRESS.exists(): return 0
    times = []
    for ln in PROGRESS.read_text(errors="ignore").splitlines():
        try:
            times.append(datetime.strptime(ln.split("]")[0].lstrip("["), "%H:%M:%S"))
        except Exception: pass
    if not times: return 0
    K = 1
    for i in range(len(times) - 1, 0, -1):
        dt = (times[i] - times[i-1]).total_seconds()
        if dt < 0: dt += 86400
        if 240 <= dt <= 420: K += 1
        else: break
    return K

def corr(a, b):
    if len(a) < 3: return 0.0
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x-ma)*(y-mb) for x, y in zip(a, b))
    da = sum((x-ma)**2 for x in a) ** 0.5
    db = sum((y-mb)**2 for y in b) ** 0.5
    return num / (da*db) if da and db else 0.0

def main():
    recs = [json.loads(l) for l in REC.read_text().splitlines() if l.strip()]
    health = []
    for l in HEALTH.read_text(errors="ignore").splitlines():
        try:
            d = json.loads(l)
            ts = parse_ts(d.get("timestamp"))
            if ts and isinstance(d.get("error_pct"), (int, float)):
                health.append((ts, d["error_pct"]))
        except Exception: pass
    health.sort()

    acts = Counter(r.get("action", "?") for r in recs)
    print(f"📋 Recs totales: {len(recs)} | distribución de acciones: {dict(acts)}")
    if health:
        print(f"📋 Health log: {len(health)} entradas ({health[0][0]:%m-%d %H:%M} → {health[-1][0]:%m-%d %H:%M})")

    K = min(contar_ciclos_recientes(), len(recs))
    print(f"📋 Cadena continua de ciclos: {K} → juzgando las últimas {K} recs\n")

    tz = health[-1][0].tzinfo if health else None
    t_end = datetime.fromtimestamp(REC.stat().st_mtime)
    if tz: t_end = t_end.replace(tzinfo=tz)

    pairs = []
    for i in range(len(recs) - K, len(recs)):
        r = recs[i]
        t_pred = t_end - timedelta(minutes=5.5 * (len(recs) - 1 - i))
        t_target = t_pred + timedelta(minutes=5)
        cand = [(abs((ts - t_target).total_seconds()), e) for ts, e in health
                if abs((ts - t_target).total_seconds()) <= 240]
        if not cand: continue
        _, real = min(cand)
        prev = [e for ts, e in health if 0 <= (t_pred - ts).total_seconds() <= 1800]
        pairs.append((r["predicted_error"], real, prev[-1] if prev else None, r.get("action", "?")))

    if len(pairs) < 8:
        print(f"⚠️ Solo {len(pairs)} pares emparejables → muestra insuficiente hoy.")
        print("   El juicio DEFINITIVO llega en 48h con las recs instrumentadas (Bloque 1).")
        return

    P = [p[0] for p in pairs]; R = [p[1] for p in pairs]
    mae_i = statistics.mean(abs(p - r) for p, r, _, _ in pairs)
    mae_m = statistics.mean(abs(statistics.mean(R) - r) for r in R)
    pers = [(p, r, pv) for p, r, pv, _ in pairs if pv is not None]
    mae_p = statistics.mean(abs(pv - r) for _, r, pv in pers) if pers else None

    print(f"── Resultados sobre {len(pairs)} pares ──")
    print(f"   Error real medio:       {statistics.mean(R):.3f}%")
    print(f"   Predicho medio Inkling: {statistics.mean(P):.3f}%")
    print(f"   Correlación pred-vs-real: {corr(P, R):+.3f}")
    print(f"   MAE Inkling:      {mae_i:.4f}")
    if mae_p is not None:
        print(f"   MAE persistencia: {mae_p:.4f}  ← línea base 1 (a vencer)")
    print(f"   MAE media fija:   {mae_m:.4f}  ← línea base 2 (a vencer)")

    print("\n── Últimos 5 pares (predicho → real) ──")
    for p, r, pv, a in pairs[-5:]:
        print(f"   {p:.3f} → {r:.3f}  ({a})")

    print("\n═══ VEREDICTO PRELIMINAR ═══")
    gana_p = mae_p is not None and mae_i < mae_p
    gana_m = mae_i < mae_m
    r_c = corr(P, R)
    if r_c >= 0.4 and gana_p and gana_m:
        print("🏆 ASCENSO: tiene señal real y vence a ambas líneas base.")
        print("   → Merece dientes en el Bridge (los implementamos cuando confirmes).")
    elif r_c >= 0.4 or (gana_p and gana_m):
        print("🟡 SEÑAL PARCIAL: acierta algo pero no domina ambas bases.")
        print("   → Seguir como testigo 48h con datos instrumentados y re-juzgar.")
    else:
        print("🔴 SIN SEÑAL: no vence ni a la persistencia ni a la media.")
        print("   → Decorativo confirmado: jubilación con honores de testigo,")
        print("     o re-entrenamiento (Fase C2) antes de cualquier ascenso.")

if __name__ == "__main__":
    main()
