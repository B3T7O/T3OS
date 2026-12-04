"""EXP-086.1 (v2.1) · calibracion AR(1) del gemelo con el esquema REAL de T3OS.

Modos automaticos segun las llaves disponibles:
  A) hay 'power' (W)             -> T' = c0 + c1*T + c2*P  (gain equilibrio = c2/(1-c1))
  B) hay 'frequency' + 'voltage' -> P = k0*f*V^2, igual que A (el producto gain*k queda correcto)
  C) sin potencia ni frecuencia  -> T' = c0 + c1*T: tau y sigma MEDIDOS (requiere
     ventana estacionaria y dt < 2.5*tau), equilibrio anclado a tu setpoint real
  D) ventana no identificable (tendencia, c1 fuera de rango, o tau fisicamente
     implausible) -> solo se ancla el equilibrio a la temperatura operativa
     reciente; tau/sigma/gain quedan PLACEHOLDER con la razon exacta documentada.

Uso: python3 gym/twin/calibrate.py --file gym/data/ultimate_nutrition.jsonl
"""
import argparse
import json
import math
import statistics as st
from datetime import datetime, timezone
from pathlib import Path

GAIN0 = 0.9       # placeholder fisico hasta 086.1 (C/W)
POWER_K0 = 0.015  # placeholder fisico hasta 086.1
F_REF = 580       # MHz de referencia (punto dulce EXP-038) cuando no hay frequency


def parse_ts(raw):
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip()
    try:
        return float(s)
    except ValueError:
        pass
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except ValueError:
        return None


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
                T = float(fis["temp"])
            except (KeyError, TypeError, ValueError):
                continue
            if T <= 0:
                continue
            P = f = v = None
            try:
                P = float(fis["power"])
                if P <= 0:
                    P = None
            except (KeyError, TypeError, ValueError):
                pass
            try:
                f = float(fis["frequency"])
            except (KeyError, TypeError, ValueError):
                pass
            try:
                v = float(fis["voltage"])
            except (KeyError, TypeError, ValueError):
                pass
            ts = parse_ts(d.get("timestamp") or d.get("ts") or d.get("t"))
            rows.append((ts, T, P, f, v))
    return rows


def median_dt(ts_all):
    dts = sorted(b - a for a, b in zip(ts_all, ts_all[1:]) if b > a)
    return dts[len(dts) // 2] if dts else None


def ols_1d(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx < 1e-9:
        return None
    c1 = sxy / sxx
    return c1, my - c1 * mx


def ols_2d(xs, ps, ys):
    mx, mp, my = st.mean(xs), st.mean(ps), st.mean(ys)
    sTT = sum((x - mx) ** 2 for x in xs)
    sPP = sum((p - mp) ** 2 for p in ps)
    sTP = sum((x - mx) * (p - mp) for x, p in zip(xs, ps))
    sTy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sPy = sum((p - mp) * (y - my) for p, y in zip(ps, ys))
    det = sTT * sPP - sTP * sTP
    if abs(det) < 1e-9:
        return None
    c1 = (sTy * sPP - sPy * sTP) / det
    c2 = (sPy * sTT - sTy * sTP) / det
    return c1, c2, my - c1 * mx - c2 * mp


def residual_std(preds_ys):
    return st.pstdev([y - p for (p, y) in preds_ys]) if len(preds_ys) > 1 else 0.0


def sigma_from_resid(s, c1, kappa):
    return s * math.sqrt(2.0 * kappa) / math.sqrt(max(1e-9, 1.0 - c1 * c1))


def pair_filter(rows, dt):
    out = []
    for r0, r1 in zip(rows, rows[1:]):
        if r0[0] is not None and abs((r1[0] - r0[0]) - dt) > 0.25 * dt:
            continue
        out.append((r0, r1))
    return out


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
        dt = median_dt(ts_all)
    if not dt:
        print("[calibrate] sin timestamps ni --dt: NO ajusto (no interpolo en silencio)")
        return

    n_power = sum(1 for r in rows if r[2] is not None)
    n_fv = sum(1 for r in rows if r[3] is not None and r[4] is not None)
    modo = "A" if n_power >= 50 else ("B" if n_fv >= 50 else "C")
    print(f"[calibrate] modo {modo} | power en {n_power} filas | freq+volt en {n_fv} | dt={dt}s | {len(rows)} filas")

    out = dict(fuente=str(a.file), dt_seg=dt, pares=0)

    if modo in ("A", "B"):
        def p_of(r):
            if r[2] is not None:
                return r[2]
            return POWER_K0 * r[3] * (r[4] / 1000.0) ** 2

        xs, ps, ys = [], [], []
        for r0, r1 in pair_filter(rows, dt):
            xs.append(r0[1])
            ps.append(p_of(r0))
            ys.append(r1[1])
        out["pares"] = len(xs)
        fit = ols_2d(xs, ps, ys) if len(xs) >= 50 else None
        if fit is None:
            print("[calibrate] regresion 2D singular o insuficiente -> caigo a modo C")
            modo = "C"
        else:
            c1, c2, c0 = fit
            if not (0.0 < c1 < 1.0):
                print(f"[calibrate] c1={c1:.4f} fuera de (0,1): no es un OU estable")
                return
            tau = -dt / math.log(c1)
            kappa = 1.0 / tau
            s = residual_std([(c0 + c1 * x + c2 * p, y) for x, p, y in zip(xs, ps, ys)])
            sigma = sigma_from_resid(s, c1, kappa)
            power_k = POWER_K0
            if modo == "A":
                ks = [r[2] / (r[3] * (r[4] / 1000.0) ** 2) for r in rows if r[2] and r[3] and r[4]]
                if len(ks) >= 20:
                    power_k = sorted(ks)[len(ks) // 2]
            out.update(
                tau=round(tau, 2), gain=round(c2 / (1.0 - c1), 4), power_k=round(power_k, 6),
                sigma=round(sigma, 4), t_amb=round(c0 / (1.0 - c1), 1), t_init=round(c0 / (1.0 - c1), 1),
                modo=modo,
                nota="voltaje en mV; gain = c2/(1-c1) equilibrio; recalibrar tras Dirac 086.1",
            )

    if modo == "C":
        xs, ys = [], []
        for r0, r1 in pair_filter(rows, dt):
            xs.append(r0[1])
            ys.append(r1[1])
        out["pares"] = len(xs)
        fit = ols_1d(xs, ys) if len(xs) >= 50 else None
        if fit is None:
            print(f"[calibrate] insuficiente: {len(xs)} pares consecutivos")
            return
        c1, c0 = fit
        vs = [r[4] for r in rows if r[4] is not None]
        v_med = st.median(vs) if vs else 1450.0

        # sanidad fisica: un ASIC ventilado tiene tau en decenas de segundos.
        # tau fuera de [3,600]s significa ventana no identificable (tendencia o dt inadecuado)
        tau_ok = False
        tau_est = None
        if 0.0 < c1 < 1.0:
            tau_est = -dt / math.log(c1)
            tau_ok = 3.0 <= tau_est <= 600.0
            if tau_ok and dt > 2.5 * tau_est:
                print(f"[calibrate] AVISO: dt={dt}s grande frente a tau={tau_est:.0f}s -> tau poco confiable")

        if not tau_ok:
            # Modo D: OU no identificable en esta ventana (tendencia c1>=1, casi-integrada
            # c1~1 con tau absurdo, o ruido dominante c1<=0) -> solo se ancla el equilibrio
            cola = [r[1] for r in rows[-20:]]
            mu_tail = st.median(cola)
            s_tail = st.pstdev(cola) if len(cola) > 1 else 0.35
            tau_ph = 45.0
            sigma = s_tail * math.sqrt(2.0 / tau_ph)
            P_ref = POWER_K0 * F_REF * (v_med / 1000.0) ** 2
            t_amb = mu_tail - GAIN0 * P_ref
            razon = (f"c1={c1:.3f}" if not (0.0 < c1 < 1.0) else f"tau={tau_est:.0f}s implausible")
            out.update(
                tau=tau_ph, gain=GAIN0, power_k=POWER_K0,
                sigma=round(sigma, 4), t_amb=round(t_amb, 1), t_init=round(mu_tail, 1),
                modo="D_tendencia", setpoint_ref={"MHz": F_REF, "mV": v_med},
                mu_operativo=round(mu_tail, 1),
                nota=f"ventana no identificable ({razon}, dt={dt}s): tau/sigma/gain PLACEHOLDER; "
                     "solo mu_operativo medido. Ejecuta el Dirac (capture_step.py) para identificacion real",
            )
        else:
            tau = tau_est
            kappa = 1.0 / tau
            s = residual_std([(c0 + c1 * x, y) for x, y in zip(xs, ys)])
            sigma = sigma_from_resid(s, c1, kappa)
            mu_now = c0 / (1.0 - c1)
            P_ref = POWER_K0 * F_REF * (v_med / 1000.0) ** 2
            t_amb = mu_now - GAIN0 * P_ref  # ancla: el gemelo reposa en TU temperatura real
            out.update(
                tau=round(tau, 2), gain=GAIN0, power_k=POWER_K0,
                sigma=round(sigma, 4), t_amb=round(t_amb, 1), t_init=round(mu_now, 1),
                modo="C_solo_tau", setpoint_ref={"MHz": F_REF, "mV": v_med},
                mu_medido=round(mu_now, 1),
                nota="sin power/frequency en los logs: tau+sigma+equilibrio MEDIDOS; "
                     "gain/power_k aproximados; recalibrar tras Dirac 086.1 o con axeos_logs a 2s",
            )

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    mu_key = "mu_medido" if "mu_medido" in out else ("mu_operativo" if "mu_operativo" in out else None)
    extra = f"  equilibrio~{out[mu_key]}C (setpoint {out['setpoint_ref']})" if mu_key else ""
    print(f"[calibrate] OK -> {a.out}")
    print(f"  tau={out['tau']}s  gain={out['gain']} C/W  sigma={out['sigma']}  t_amb={out['t_amb']}C  pares={out['pares']}{extra}")


if __name__ == "__main__":
    main()
