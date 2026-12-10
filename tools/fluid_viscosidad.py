#!/usr/bin/env python3
# tools/fluid_viscosidad.py — v2: Re* robusto (MAD), caza de picos, razones de rechazo
# Re* = lambda * sigma_L. Dos versiones:
#   clasico : sigma = desviacion estandar (sensible a picos)
#   robusto : sigma = 1.4826*MAD (ignora picos) -> clasifica el regimen
# Uso:
#   python3 tools/fluid_viscosidad.py --min 10
#   python3 tools/fluid_viscosidad.py --min 120
#   python3 tools/fluid_viscosidad.py --min 15 --loop 300

import json, argparse, statistics, time, urllib.request
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
EV     = ROOT/"logs"/"proxy_events.jsonl"
FEED   = ROOT/"logs"/"fluid_viscosidad.jsonl"
BITAXE = "http://192.168.18.45/api/system/info"
POOL_DIFF, TARGET = 1000, 2**32

def cargar(minutos):
    if not EV.exists(): return []
    corte = time.time()*1000 - minutos*60_000
    out = []
    for ln in EV.read_text(errors="ignore").splitlines():
        try:
            e = json.loads(ln)
            if e.get("ts_ms",0) >= corte: out.append(e)
        except Exception: pass
    return out

def bitaxe():
    try:
        with urllib.request.urlopen(BITAXE, timeout=3) as r:
            d = json.loads(r.read().decode())
        hr   = float(d.get("hashRate_10m") or 0)
        diff = float(d.get("poolDifficulty") or POOL_DIFF)
        razones = {str(x.get("message","?")): int(x.get("count",0))
                   for x in (d.get("sharesRejectedReasons") or [])}
        return hr, diff, razones
    except Exception:
        return 0.0, POOL_DIFF, {}

def pct(v_orden, p):
    if not v_orden: return 0.0
    return v_orden[min(len(v_orden)-1, int(p*len(v_orden)))]

def hms(ts_ms):
    return time.strftime("%H:%M:%S", time.localtime(ts_ms/1000))

def analizar(minutos):
    evs  = cargar(minutos)
    subs = [e for e in evs if e.get("event")=="share_submit"]
    res  = [e for e in evs if e.get("event")=="share_result"]
    jobs = sorted([e for e in evs if e.get("event")=="job_notify"], key=lambda e: e["ts_ms"])
    if len(res) < 5:
        print("Pocos datos aún (necesito >=5 share_result)."); return

    t0 = min(e["ts_ms"] for e in evs); t1 = max(e["ts_ms"] for e in evs)
    ventana_s = max((t1-t0)/1000.0, 1.0)
    lam = len(subs)/ventana_s

    lats    = sorted(e["latency_ms"] for e in res)
    n       = len(lats)
    mu      = statistics.mean(lats)
    sigma   = statistics.pstdev(lats) if n >= 2 else 0.0
    med     = statistics.median(lats)
    mad     = statistics.median([abs(x-med) for x in lats]) if n >= 2 else 0.0
    sig_rob = 1.4826*mad
    re_clas = lam * (sigma/1000.0)
    re_rob  = lam * (sig_rob/1000.0)

    acept = sum(1 for e in res if e.get("accepted"))/n
    rech  = [e for e in res if not e.get("accepted")]

    # transiciones de bloque por cambio de prefijo de job_id
    trans, prev = [], None
    for j in jobs:
        p = str(j.get("job_id","?"))[:8]
        if prev is not None and p != prev: trans.append(j["ts_ms"])
        prev = p
    bloqueados = sum(1 for j in jobs if j.get("bloqueado"))

    # picos: latencia > max(3*mediana, mediana+10*sigma_robusta)
    umbral = max(3*med, med + 10*sig_rob)
    picos  = [e for e in res if e["latency_ms"] > umbral]
    ts_sub = {e.get("id"): e["ts_ms"] for e in subs}
    job_ts = [j["ts_ms"] for j in jobs]

    hr, diff, razones = bitaxe()
    lam_exp = (hr*1e9)/(diff*TARGET) if hr > 0 else 0.0
    cont = (lam/lam_exp) if lam_exp > 0 else None

    reg = "LAMINAR" if re_rob < 0.1 else ("TURBULENTO" if re_rob > 1.0 else "TRANSICION")

    print("="*64)
    print(f"🧪 Viscosidad v2 — ventana {ventana_s/60:.1f} min | {n} shares")
    if lam_exp > 0:
        print(f"   λ medida: {lam:.3f} | λ esperada: {lam_exp:.3f} | Continuidad: {cont:.2f}")
    else:
        print(f"   λ medida: {lam:.3f} (Bitaxe no reachable)")
    print(f"   Latencia: media {mu:.1f} ms | p50 {med:.1f} | p95 {pct(lats,.95):.1f} | máx {lats[-1]:.1f}")
    print(f"   σ clásica {sigma:.1f} ms | σ robusta (MAD) {sig_rob:.1f} ms")
    print(f"   🌊 Re* clásico {re_clas:.4f} | Re* robusto {re_rob:.4f} → {reg}")
    print(f"   Aceptación: {acept*100:.2f}% | rechazados: {len(rech)}")
    if razones: print(f"   Razones acumuladas (API): {razones}")
    print(f"   Jobs: {len(jobs)} notify | {len(trans)} transiciones | {bloqueados} bloqueados")
    if rech:
        print("   🚨 Rechazados (hora local, latencia):")
        for e in rech[-5:]:
            print(f"      {hms(e['ts_ms'])}  lat={e['latency_ms']:.0f} ms  reason={e.get('reason')}")
    if picos:
        print(f"   ⚡ PICOS > {umbral:.0f} ms: {len(picos)}")
        for e in sorted(picos, key=lambda x: -x['latency_ms'])[:3]:
            st = ts_sub.get(e.get("id"))
            cerca = st is not None and any(abs(t-st) <= 3000 for t in job_ts)
            print(f"      {hms(e['ts_ms'])}  {e['latency_ms']:.0f} ms{'  [job ±3s]' if cerca else ''}")
    else:
        print("   ⚡ Sin picos sobre el umbral")

    out = dict(ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               ventana_s=round(ventana_s), n_shares=n, lam=round(lam,4),
               lam_exp=round(lam_exp,4) if lam_exp else None,
               continuidad=round(cont,3) if cont else None,
               lat_media_ms=round(mu,1), p50_ms=round(med,1),
               p95_ms=round(pct(lats,.95),1), max_ms=round(lats[-1],1),
               sigma_ms=round(sigma,2), sigma_rob_ms=round(sig_rob,2),
               re_clasico=round(re_clas,5), re_robusto=round(re_rob,5),
               aceptacion=round(acept,4), rechazados=len(rech),
               picos=len(picos), jobs=len(jobs), transiciones=len(trans),
               bloqueados=bloqueados, razones=razones, regimen=reg)
    with FEED.open("a") as f: f.write(json.dumps(out)+"\n")
    print(f"   Feed: {FEED}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=float, default=10)
    ap.add_argument("--loop", type=float, default=0)
    a = ap.parse_args()
    if a.loop > 0:
        while True:
            try: analizar(a.min)
            except Exception as e: print("Error:", e)
            time.sleep(a.loop)
    else:
        analizar(a.min)
