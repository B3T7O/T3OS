#!/usr/bin/env python3
"""
tools/nonce_entropy_lab.py  (EXP-084)
Laboratorio de aleatoriedad para nonces de 32 bits (historicos / de shares).

Objetivo HONESTO: no se puede predecir un nonce (SHA-256d no tiene estructura).
Esto sirve para (1) demostrarlo con tus datos (control negativo) y (2) tener una
linea base de aleatoriedad: si un dia sale sesgo, algo cambio (fuente, hardware, bug).

Uso:
  python3 tools/nonce_entropy_lab.py archivo.jsonl                 # campo "nonce"
  python3 tools/nonce_entropy_lab.py archivo.csv --field nonce
  python3 tools/nonce_entropy_lab.py archivo.txt --hex             # un nonce por linea
  python3 tools/nonce_entropy_lab.py archivo.jsonl --json data/processed/nonce_entropy_report.json
Formatos: .json (lista), .jsonl, .csv (con cabecera), .txt (uno por linea).
Valores: enteros, "0x..." o hex de 8 digitos con letras; --hex / --dec fuerzan la base.
"""
import argparse
import csv
import json
import math
import re
import time
import zlib

import numpy as np

KEYS = ("nonce", "Nonce", "nonce_hex", "n")
ALPHA = 0.001  # umbral por prueba (bajo, para que ruido normal casi nunca dispare)


# ---------------- carga ----------------
def _parse_value(v, base):
    if isinstance(v, bool):
        raise ValueError("bool")
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    s = str(v).strip()
    if s.lower().startswith("0x"):
        return int(s, 16)
    if base == 16:
        return int(s, 16)
    if base == 10:
        return int(s)
    if re.fullmatch(r"[0-9a-fA-F]{8}", s) and not s.isdigit():
        return int(s, 16)
    return int(s)


def _pick(obj, field):
    if not isinstance(obj, dict):
        return obj
    names = [field] if field else list(KEYS)
    for name in names:
        cur = obj
        for part in name.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                cur = None
                break
        if cur is not None:
            return cur
    raise KeyError(f"no encontre el campo {names}")


def load_nonces(path, field=None, base=None):
    raw, skipped = [], 0
    text = open(path, encoding="utf-8", errors="replace").read()
    items = []
    if path.endswith(".json"):
        data = json.loads(text)
        items = data if isinstance(data, list) else data.get("nonces", [])
    elif path.endswith(".csv"):
        items = list(csv.DictReader(text.splitlines()))
    else:
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("{"):
                try:
                    items.append(json.loads(line))
                    continue
                except json.JSONDecodeError:
                    skipped += 1
                    continue
            items.append(line)
    for it in items:
        try:
            v = _parse_value(_pick(it, field), base)
            if 0 <= v < 2 ** 32:
                raw.append(v)
            else:
                skipped += 1
        except Exception:
            skipped += 1
    return np.array(raw, dtype=np.uint64), skipped


# ---------------- estadistica ----------------
def chi2_sf_approx(x, k):
    """Wilson-Hilferty (buena para k >= 30); se usa si no hay scipy."""
    z = ((x / k) ** (1 / 3) - (1 - 2 / (9 * k))) / math.sqrt(2 / (9 * k))
    return 0.5 * math.erfc(z / math.sqrt(2))


def chi2_sf(x, k):
    try:
        from scipy.stats import chi2
        return float(chi2.sf(x, k))
    except Exception:
        return chi2_sf_approx(x, k)


def norm_p(z):
    return math.erfc(abs(z) / math.sqrt(2))


def bits_matrix(a):
    return ((a[:, None] >> np.arange(31, -1, -1, dtype=np.uint64)) & 1).astype(np.int8)


def run_tests(nonces):
    n = len(nonces)
    t = {}
    B = bits_matrix(nonces)

    # 1. bytes (4 posiciones): chi-cuadrado 256 bins por posicion y agrupado
    byts = np.stack([(nonces >> np.uint64(s)) & np.uint64(255) for s in (24, 16, 8, 0)], 1).astype(int)
    ps = []
    for j in range(4):
        obs = np.bincount(byts[:, j], minlength=256)
        ps.append(chi2_sf(float(((obs - n / 256) ** 2 / (n / 256)).sum()), 255))
    t["bytes_chi2 (min de 4 posiciones, ajustado)"] = (min(ps) * 4, min(ps))

    # 2. frecuencia de cada bit (z-test), Bonferroni x32
    ones = B.sum(0)
    z = (ones - n / 2) / math.sqrt(n / 4)
    pb = [norm_p(v) for v in z]
    t["bits_frecuencia (min de 32 bits, ajustado)"] = (min(pb) * 32, float(np.abs(z).max()))

    # 3. KS vs uniforme [0, 2^32)
    u = np.sort(nonces.astype(float) / 2 ** 32)
    i = np.arange(1, n + 1)
    D = max((i / n - u).max(), (u - (i - 1) / n).max())
    t["ks_uniforme"] = (min(1.0, 2 * math.exp(-2 * n * D * D)), float(D))

    # 4. rachas (mediana)
    med = np.median(nonces.astype(float))
    s = (nonces.astype(float) > med).astype(int)
    n1, n2 = int(s.sum()), int((1 - s).sum())
    runs = 1 + int((s[1:] != s[:-1]).sum())
    mu = 2 * n1 * n2 / (n1 + n2) + 1
    var = 2 * n1 * n2 * (2 * n1 * n2 - n1 - n2) / ((n1 + n2) ** 2 * (n1 + n2 - 1))
    zr = (runs - mu) / math.sqrt(var)
    t["rachas (orden temporal)"] = (norm_p(zr), float(zr))

    # 5. correlacion serial lag-1
    x = nonces.astype(float)
    r = float(np.corrcoef(x[:-1], x[1:])[0, 1])
    t["correlacion_serial_lag1"] = (norm_p(r * math.sqrt(n - 1)), r)

    # 6. peso de Hamming ~ Binomial(32, 1/2)
    w = B.sum(1)
    pmf = np.array([math.comb(32, k) / 2 ** 32 for k in range(33)])
    lo, hi = 9, 23
    exp = np.concatenate([[pmf[:lo].sum()], pmf[lo:hi + 1], [pmf[hi + 1:].sum()]]) * n
    obs = np.concatenate([[np.sum(w < lo)], np.bincount(w, minlength=33)[lo:hi + 1], [np.sum(w > hi)]])
    t["peso_hamming_chi2"] = (chi2_sf(float(((obs - exp) ** 2 / exp).sum()), len(exp) - 1), None)

    # 7. duplicados (cumpleanos)
    dups = n - len(set(nonces.tolist()))
    exp_d = n * (n - 1) / 2 / 2 ** 32
    pd = 1 - sum(math.exp(-exp_d) * exp_d ** k / math.factorial(k) for k in range(dups)) if dups else 1.0
    t[f"duplicados (obs={dups}, esp~{exp_d:.3f})"] = (max(pd, 0.0), float(dups))

    # 8. compresion (informativo): debe ser ~ >= 1.0
    raw = nonces.astype(">u4").tobytes()
    ratio = len(zlib.compress(raw, 9)) / len(raw)

    # 9. control negativo: predictor lineal bit a bit (prev -> siguiente), 70/30 cronologico
    X = np.hstack([2.0 * B[:-1] - 1, np.ones((n - 1, 1))])
    Y = 2.0 * B[1:] - 1
    cut = int(0.7 * (n - 1))
    W, *_ = np.linalg.lstsq(X[:cut], Y[:cut], rcond=None)
    pred = np.sign(X[cut:] @ W)
    m = len(pred)
    acc = (pred == Y[cut:]).mean(0)
    zz = (acc - 0.5) / math.sqrt(0.25 / m)
    pp = [norm_p(v) for v in zz]
    t["predictor_lineal (min de 32 bits, ajustado)"] = (min(pp) * 32, float(acc.max()))
    return t, ratio, float(acc.mean())


def report(nonces, skipped, source):
    n = len(nonces)
    tests, ratio, mean_acc = run_tests(nonces)
    rows, flagged = [], []
    for name, (p, stat) in tests.items():
        ok = p >= ALPHA
        if not ok:
            flagged.append(name)
        rows.append({"test": name, "p_value": round(min(p, 1.0), 6), "stat": None if stat is None else round(stat, 6), "ok": ok})
    return {
        "source": source, "n": n, "skipped": skipped, "alpha": ALPHA,
        "compress_ratio": round(ratio, 4), "predictor_mean_bit_accuracy": round(mean_acc, 4),
        "tests": rows, "flagged": flagged,
        "verdict": "consistente con uniforme aleatorio" if not flagged else "ANOMALIAS: " + "; ".join(flagged),
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def print_report(rep):
    print(f"\nNonces analizados: {rep['n']:,} (descartados: {rep['skipped']}) | umbral por prueba p<{rep['alpha']}")
    print(f"{'Prueba':52s}{'p-valor':>10s}  Resultado")
    for r in rep["tests"]:
        print(f"{r['test']:52s}{r['p_value']:10.4f}  {'ok' if r['ok'] else 'ANOMALIA'}")
    print(f"\nCompresion zlib: {rep['compress_ratio']} (aleatorio ~1.0) | "
          f"acierto medio del predictor por bit: {rep['predictor_mean_bit_accuracy']:.4f} (azar = 0.5000)")
    print(f"VEREDICTO: {rep['verdict']}")
    if rep["n"] < 1000:
        print("Aviso: con menos de 1000 nonces las pruebas tienen poca potencia.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--field")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--hex", action="store_true")
    g.add_argument("--dec", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    nonces, skipped = load_nonces(a.file, a.field, 16 if a.hex else 10 if a.dec else None)
    if len(nonces) < 100:
        raise SystemExit(f"Solo {len(nonces)} nonces validos (descartados {skipped}). Revisa --field / --hex / --dec.")
    print("Primeros valores leidos:", [hex(int(v)) for v in nonces[:3]], "(comprueba que sean los correctos)")
    rep = report(nonces, skipped, a.file)
    print_report(rep)
    if a.json:
        import os
        os.makedirs(os.path.dirname(a.json) or ".", exist_ok=True)
        json.dump(rep, open(a.json, "w"), indent=2, ensure_ascii=False)
        print(f"JSON guardado en {a.json}")


if __name__ == "__main__":
    main()
