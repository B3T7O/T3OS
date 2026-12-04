"""EXP-086.1 (v1 con datos que ya tienes): ajuste AR(1) del gemelo desde tus logs.

Regresion  T[k+1] = c0 + c1*T[k] + c2*P[k]   (P = potencia reportada en W)
y reconstruccion: tau = -dt/ln(c1) · gain = c2 · t_amb = c0/(1-c1) · sigma de residuos.
power_k se estima de la mediana de P/(f*V^2) si los logs traen frequency/voltage.

Uso:  python3 gym/twin/calibrate.py --file gym/data/ultimate_nutrition.jsonl
Sin timestamps en los logs pasa --dt <cadencia_segundos>. Si no hay dt: NO ajusta
(no interpola en silencio, mismo criterio del integrador 84.4).
"""
import argparse
import json
import math
import statistics as st
from pathlib import Path


def read_rows(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            fis = d.get("fisica", d)
            try:
                T = float(fis.get("temp"))
                P = float(fis.get("power"))
            except (TypeError, ValueError):
                continue
            if P <= 0 or T <= 0:
                continue
            f = v = ts = None
            for key in ("frequency",):
                try:
                    f = float(fis[key])
                except (TypeError, ValueError, KeyError):
                    f = None
            for key in ("voltage",):
                try:
                    v = float(fis[key])
                except (TypeError, ValueError, KeyError):
                    v = None
            for key in ("ts", "timestamp", "t"):
                raw = d.get(key, fis.get(key))
                try:
                    ts = float(raw)
                    break
                except (TypeError, ValueError):
                    ts = None
            rows.append((ts, T, P, f, v))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="gym/data/ultimate_nutrition.jsonl")
    ap.add_argument("--out", default="gym/experts/twin_params.json")
    ap.add_argument("--dt", type=float, default=None, help="cadencia en s si no hay timestamps")
    a = ap.parse_args()

    rows = read_rows(a.file)
    if len(rows) < 50:
        print(f"[calibrate] insuficiente: {len(rows)} filas utiles (necesito >=50)")
        return

    ts_all = [r[0] for r in rows]
    dt = a.dt
    if dt is None and all(t is not None for t in ts_all):
        dts = sorted(nxt - cur for cur, nxt in zip(ts_all, ts_all[1:]) if nxt > cur)
        dt = dts[len(dts) // 2] if dts else None
    if not dt:
        print("[calibrate] sin timestamps ni --dt: NO ajusto (no interpolo en silencio)")
        return

    # power_k: mediana de P/(f*V^2) con V en mV -> kV
    ks = [P / (f * (v / 1000.0) ** 2) for (_, _, P, f, v) in rows if f and v and f > 0 and v > 0]
    power_k = sorted(ks)[len(ks) // 2] if len(ks) >= 20 else 0.015

    # pares consecutivos con dt razonable (huecos -> segmenta, no interpola)
    xs, ys = [], []
    for r0, r1 in zip(rows, rows[1:]):
        (t0, T0, P0, _, _), (t1, T1, _, _, _) = r0, r1
        if t0 is not None and abs((t1 - t0) - dt) > 0.25 * dt:
            continue
        xs.append((T0, P0))
        ys.append(T1)
    n = len(xs)
    if n < 50:
        print(f"[calibrate] solo {n} pares consecutivos utiles")
        return

    mT = st.mean(x[0] for x in xs)
    mP = st.mean(x[1] for x in xs)
    my = st.mean(ys)
    sTT = sum((x[0] - mT) ** 2 for x in xs)
    sPP = sum((x[1] - mP) ** 2 for x in xs)
    sTP = sum((x[0] - mT) * (x[1] - mP) for x in xs)
    sTy = sum((x[0] - mT) * (y - my) for x, y in zip(xs, ys))
    sPy = sum((x[1] - mP) * (y - my) for x, y in zip(xs, ys))
    det = sTT * sPP - sTP * sTP
    if abs(det) < 1e-9:
        print("[calibrate] matriz singular (¿potencia constante en toda la ventana?)")
        return
    c1 = (sTy * sPP - sPy * sTP) / det
    c2 = (sPy * sTT - sTy * sTP) / det
    c0 = my - c1 * mT - c2 * mP
    resid = [y - (c0 + c1 * x[0] + c2 * x[1]) for x, y in zip(xs, ys)]
    s = st.pstdev(resid) if n > 1 else 0.0

    if not (0.0 < c1 < 1.0):
        print(f"[calibrate] c1={c1:.4f} fuera de (0,1): no es un OU estable con estos datos")
        return
    tau = -dt / math.log(c1)
    t_amb = c0 / (1.0 - c1)
    gain_eq = c2 / (1.0 - c1)   # ganancia de EQUILIBRIO (C/W): mu = t_amb + gain*P
    kappa = 1.0 / tau
    sigma = s * math.sqrt(2.0 * kappa) / math.sqrt(max(1e-9, 1.0 - c1 * c1))

    out = dict(
        tau=round(tau, 2), gain=round(gain_eq, 4), power_k=round(power_k, 6),
        sigma=round(sigma, 4), t_amb=round(t_amb, 1), t_init=round(t_amb, 1),
        fuente=str(a.file), dt_seg=dt, pares=n,
        nota="voltaje asumido en mV; gain = c2/(1-c1) (equilibrio C/W); recalibrar tras el experimento Dirac de 086.1",
    )
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[calibrate] OK -> {a.out}")
    print(f"  tau={tau:.1f}s  gain={gain_eq:.4f} C/W (equilibrio)  power_k={power_k:.6f}  sigma={sigma:.3f}  t_amb={t_amb:.1f}C  pares={n}")


if __name__ == "__main__":
    main()
