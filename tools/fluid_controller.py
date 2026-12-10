#!/usr/bin/env python3
# tools/fluid_controller.py — T3OS Controlador de Fluidos v3 (MODO SOMBRA)
# Fuente: logs/overclock_watchdog.log (muestras cada ~30 s)
# Metricas: lambda medida vs esperada (continuidad), dispersion Poisson,
#           ratio de stales, costo de valvula (stales tras cambio de freq)
# NO actua sobre el hardware. Solo observa -> logs/fluid_feed.jsonl

import json, re, statistics
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC  = ROOT/"logs"/"overclock_watchdog.log"
FEED = ROOT/"logs"/"fluid_feed.jsonl"

POOL_DIFF = 1000      # poolDifficulty (de /api/system/info; actualizar si cambia)
TARGET    = 2**32     # hashes promedio por share a dificultad D
SMOOTH    = 10        # ventanas de suavizado (~5 min)

RX = re.compile(
    r"\[(\d{2}:\d{2}:\d{2})\]\s+Freq=(\d+)\s+HR=(\d+)\s+VRM=([\d.]+)C\s+ASIC=([\d.]+)C\s+"
    r"Err_inst=([\d.]+)%\s+Err_win=([\d.]+)%\s+Err_life=([\d.]+)%\s+Shares=(\d+)/(\d+)"
)

def parse():
    rows, day, last, skip = [], datetime.now().date(), None, 0
    for ln in SRC.read_text(errors="ignore").splitlines():
        m = RX.search(ln)
        if not m:
            skip += 1; continue
        h, mi, se = map(int, m.group(1).split(":"))
        t = datetime.combine(day, datetime.min.time()).replace(hour=h, minute=mi, second=se)
        if last and t < last:                      # cruce de medianoche
            day += timedelta(days=1); t += timedelta(days=1)
        last = t
        rows.append(dict(t=t, freq=int(m.group(2)), hr=float(m.group(3)),
                         ok=int(m.group(9)), rej=int(m.group(10))))
    return rows, skip

def ventanas(rows):
    out = []
    for a, b in zip(rows, rows[1:]):
        dt = (b["t"]-a["t"]).total_seconds()
        if not (0 < dt <= 300): out.append(None); continue   # hueco/reinicio
        dok, drej = b["ok"]-a["ok"], b["rej"]-a["rej"]
        if dok < 0 or drej < 0: out.append(None); continue   # contador reseteado
        out.append(dict(t=b["t"], dt=dt, freq=b["freq"], fc=b["freq"]!=a["freq"],
                        dok=dok, drej=drej, lam=dok/dt,
                        lam_exp=(b["hr"]*1e9)/(POOL_DIFF*TARGET),
                        stale=drej/max(dok+drej,1)))
    return out

def main():
    if not SRC.exists(): return print(f"No existe {SRC}")
    rows, skip = parse()
    if len(rows) < 20: return print("Muestras insuficientes.")
    wins = [w for w in ventanas(rows) if w]

    feed, valve_after, valve_base = [], [], []
    for i, w in enumerate(wins):
        prev = wins[max(0, i-SMOOTH):i]
        if prev:
            lam_s = statistics.mean(x["lam"] for x in prev)
            exp_s = statistics.mean(x["lam_exp"] for x in prev)
            st_s  = sum(x["drej"] for x in prev)/max(sum(x["dok"]+x["drej"] for x in prev),1)
            mu    = statistics.mean(x["dok"] for x in prev)
            disp  = statistics.pvariance(x["dok"] for x in prev)/mu if mu > 0 else 1.0
        else:
            lam_s, exp_s, st_s, disp = w["lam"], w["lam_exp"], w["stale"], 1.0
        cont = lam_s/exp_s if exp_s > 0 else 0.0

        if st_s > 0.03 or cont < 0.4 or disp > 6:             reg = "TURBULENTO"
        elif st_s < 0.01 and 0.6 <= cont <= 1.4 and disp <= 3: reg = "LAMINAR"
        else:                                                  reg = "TRANSICION"

        feed.append(dict(ts=w["t"].isoformat(), freq=w["freq"],
                         lam=round(w["lam"],4), lam_exp=round(w["lam_exp"],4),
                         continuidad=round(cont,3), dispersion=round(disp,2),
                         stale_5m=round(st_s,4), fc=w["fc"], regimen=reg))

        if w["fc"]: valve_after += [x["stale"] for x in wins[i+1:i+3]]
        else:       valve_base.append(w["stale"])

    FEED.write_text("\n".join(json.dumps(e) for e in feed) + "\n")

    n      = len(feed)
    lam_g  = sum(x["dok"] for x in wins)/sum(x["dt"] for x in wins)
    exp_g  = sum(x["lam_exp"]*x["dt"] for x in wins)/sum(x["dt"] for x in wins)
    st_all = sum(x["drej"] for x in wins)/max(sum(x["dok"]+x["drej"] for x in wins),1)
    regs   = {r: sum(1 for e in feed if e["regimen"]==r) for r in ("LAMINAR","TRANSICION","TURBULENTO")}

    print("="*64)
    print("🌊 T3OS Controlador de Fluidos — MODO SOMBRA (no actúa)")
    print(f"   Muestras: {len(rows)} | Ventanas: {n} | Omitidas: {skip}")
    print(f"   Rango: {rows[0]['t']:%Y-%m-%d %H:%M} → {rows[-1]['t']:%Y-%m-%d %H:%M}")
    print(f"   λ medida: {lam_g:.3f} shares/s | λ esperada: {exp_g:.3f} | Continuidad: {lam_g/exp_g:.2f}")
    print(f"   Ratio de stales global: {st_all*100:.2f}%")
    print(f"   Regímenes: LAMINAR {regs['LAMINAR']*100//max(n,1)}% | "
          f"TRANSICION {regs['TRANSICION']*100//max(n,1)}% | "
          f"TURBULENTO {regs['TURBULENTO']*100//max(n,1)}%")
    if valve_after and valve_base:
        va, vb = statistics.mean(valve_after), statistics.mean(valve_base)
        print(f"   💥 Costo de válvula: stales tras cambio de freq = {va*100:.1f}% "
              f"vs normal = {vb*100:.1f}%")
    turb = [e for e in feed if e["regimen"] == "TURBULENTO"]
    if turb:
        print("   🚨 Últimos episodios turbulentos:")
        for e in turb[-5:]:
            print(f"      {e['ts']}  freq={e['freq']}  stale_5m={e['stale_5m']*100:.1f}%  cont={e['continuidad']}")
    print(f"   Feed escrito: {FEED} ({n} eventos)")

if __name__ == "__main__":
    main()
