#!/usr/bin/env python3
"""
⚖️ JUICIO DE INKLING v2 — emparejamiento directo por timestamp.
Solo usa recomendaciones instrumentadas (con "timestamp").
Predicción hecha en T se contrasta con el error real más cercano a T+5min.
Líneas base a vencer: persistencia (último error real antes de T) y media fija.
Re-ejecutable en cualquier momento: cada ciclo de gym añade 1 rec (~5.5 min).
"""
import json, statistics, bisect
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "data/processed/inkling_recommendations.jsonl"
HEALTH = ROOT / "data/processed/bitaxe_health_log.jsonl"

def parse_ts(v):
    try:
        d = datetime.fromisoformat(str(v))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None

def corr(a, b):
    if len(a) < 3: return 0.0
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x-ma)*(y-mb) for x, y in zip(a, b))
    da = sum((x-ma)**2 for x in a) ** 0.5
    db = sum((y-mb)**2 for y in b) ** 0.5
    return num/(da*db) if da and db else 0.0

def main():
    recs = []
    for l in REC.read_text().splitlines():
        try: recs.append(json.loads(l))
        except Exception: pass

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
        print("❌ Health log vacío — no hay error real contra quien juzgar."); return
    hts = [t for t, _ in health]

    acts = Counter(r.get("action", "?") for r in recs)
    n_inst = sum(1 for r in recs if parse_ts(r.get("timestamp")))
    print(f"📋 Recs: {len(recs)} totales | {n_inst} instrumentadas | acciones: {dict(acts)}")
    print(f"📋 Health: {len(health)} entradas ({health[0][0]:%m-%d %H:%M} → {health[-1][0]:%m-%d %H:%M})\n")

    if n_inst == 0:
        print("⚠️ Aún no hay recs instrumentadas (las viejas nacieron sin fecha).")
        print("   El gym escribe 1 cada ~5.5 min → en ~2h habrá ~20, en 48h ~500.")
        print("   Re-ejecuta este comando más tarde: la muestra crece sola.")
        return

    pairs = []
    for r in recs:
        tp = parse_ts(r.get("timestamp"))
        if tp is None: continue
        tt = tp + timedelta(minutes=5)              # el error que pronosticó para ~5 min después
        i = bisect.bisect_left(hts, tt)
        real, best_dt = None, 10**9
        for j in (i-1, i):
            if 0 <= j < len(health):
                dt = abs((health[j][0] - tt).total_seconds())
                if dt <= 240 and dt < best_dt:
                    best_dt, real = dt, health[j][1]
        if real is None: continue
        k = bisect.bisect_left(hts, tp) - 1         # último error real ANTES de la predicción
        prev = health[k][1] if k >= 0 and (tp - health[k][0]).total_seconds() <= 1800 else None
        pairs.append((r["predicted_error"], real, prev, r.get("action", "?")))

    if len(pairs) < 20:
        print(f"⚠️ {len(pairs)} pares emparejados (mínimo 20 para juzgar con honor).")
        print("   Vuelve a ejecutar en un par de horas."); return

    P = [p[0] for p in pairs]; R = [p[1] for p in pairs]
    mae_i = statistics.mean(abs(p - r) for p, r, _, _ in pairs)
    mae_m = statistics.mean(abs(statistics.mean(R) - r) for r in R)
    pers = [(pv, r) for _, r, pv, _ in pairs if pv is not None]
    mae_p = statistics.mean(abs(pv - r) for pv, r in pers) if pers else None

    print(f"── Resultados sobre {len(pairs)} pares instrumentados ──")
    print(f"   Error real medio:        {statistics.mean(R):.3f}%")
    print(f"   Predicho medio Inkling:  {statistics.mean(P):.3f}%")
    print(f"   Correlación pred-vs-real: {corr(P, R):+.3f}")
    print(f"   MAE Inkling:      {mae_i:.4f}")
    if mae_p is not None:
        print(f"   MAE persistencia: {mae_p:.4f}  ← línea base 1 (a vencer)")
    print(f"   MAE media fija:   {mae_m:.4f}  ← línea base 2 (a vencer)")

    print("\n── Últimos 5 pares (predicho → real) ──")
    for p, r, pv, a in pairs[-5:]:
        print(f"   {p:.3f} → {r:.3f}  ({a})")

    print("\n═══ VEREDICTO ═══")
    gana_p = mae_p is not None and mae_i < mae_p
    gana_m = mae_i < mae_m
    r_c = corr(P, R)
    if r_c >= 0.4 and gana_p and gana_m:
        print("🏆 ASCENSO: señal real + vence ambas líneas base → merece dientes en el Bridge.")
    elif r_c >= 0.4 or (gana_p and gana_m):
        print("🟡 SEÑAL PARCIAL: acierta algo, no domina todo → acumular más y re-juzgar.")
    else:
        print("🔴 SIN SEÑAL: no vence ni a persistencia ni a media → testigo, no consejero.")

if __name__ == "__main__":
    main()
