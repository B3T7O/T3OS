#!/usr/bin/env python3
"""
tools/nonce_diagnose.py  (EXP-085)
Explica POR QUE nonce_entropy_lab marca anomalias: que bits estan sesgados, si el
sesgo es estable o cambia a lo largo del archivo (mezcla de epocas/fuentes), si
depende de otro campo (p. ej. height) y si hay dependencia SECUENCIAL real o solo
sesgo marginal. No predice nada: describe la fuente.

Uso:
  python3 tools/nonce_diagnose.py data/processed/nonces_10k.json
  python3 tools/nonce_diagnose.py data/processed/nonces_10k.json --by height
"""
import argparse
import csv
import json
import math
import re

import numpy as np


def _val(v, base=None):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return int(v)
    s = str(v).strip()
    if s.lower().startswith("0x") or base == 16:
        return int(s, 16)
    if re.fullmatch(r"[0-9a-fA-F]{8}", s) and not s.isdigit():
        return int(s, 16)
    return int(s)


def _dig(obj, name):
    cur = obj
    for part in name.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def load(path, field="nonce", by=None):
    text = open(path, encoding="utf-8", errors="replace").read()
    if path.endswith(".json"):
        d = json.loads(text)
        items = d if isinstance(d, list) else d.get("nonces", d.get("data", []))
    elif path.endswith(".csv"):
        items = list(csv.DictReader(text.splitlines()))
    else:
        items = []
        for ln in text.splitlines():
            ln = ln.strip()
            if ln.startswith("{"):
                try:
                    items.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
            elif ln:
                items.append(ln)
    peek = items[0] if items else None
    nonces, keys = [], []
    for it in items:
        try:
            v = _val(_dig(it, field) if isinstance(it, dict) else it)
            if not 0 <= v < 2 ** 32:
                continue
            k = None
            if by and isinstance(it, dict):
                kv = _dig(it, by)
                k = float(kv) if kv is not None else None
            nonces.append(v)
            keys.append(k)
        except Exception:
            continue
    return np.array(nonces, dtype=np.uint64), keys, peek


def norm_p(z):
    return math.erfc(abs(z) / math.sqrt(2))


def chi2_sf(x, k):
    try:
        from scipy.stats import chi2
        return float(chi2.sf(x, k))
    except Exception:
        z = ((x / k) ** (1 / 3) - (1 - 2 / (9 * k))) / math.sqrt(2 / (9 * k))
        return 0.5 * math.erfc(z / math.sqrt(2))


def bits(a):
    return ((a[:, None] >> np.arange(31, -1, -1, dtype=np.uint64)) & 1).astype(np.int8)


def homogeneity(flags, parts=10):
    """chi2 de homogeneidad de la proporcion de 'flags' entre tramos consecutivos."""
    chunks = np.array_split(np.asarray(flags, dtype=float), parts)
    tot, c = float(np.sum(flags)), len(flags)
    p0 = tot / c
    if p0 in (0.0, 1.0):
        return [float(ch.mean()) for ch in chunks], 1.0
    stat = 0.0
    for ch in chunks:
        a, m = ch.sum(), len(ch)
        stat += (a - m * p0) ** 2 / (m * p0) + ((m - a) - m * (1 - p0)) ** 2 / (m * (1 - p0))
    return [float(ch.mean()) for ch in chunks], chi2_sf(stat, parts - 1)


def analyze(nonces, keys=None, by=None):
    n = len(nonces)
    B = bits(nonces)
    out = {"n": n}
    msb0 = (B[:, 0] == 0)
    out["frac_below_2_31"] = float(msb0.mean())

    z = (B.sum(0) - n / 2) / math.sqrt(n / 4)
    ones = B.mean(0)
    out["biased_bits"] = [(31 - i, float(ones[i]), float(z[i])) for i in np.argsort(-np.abs(z)) if abs(z[i]) > 4][:8]

    nib = (nonces >> np.uint64(28)).astype(int)
    out["top_nibble_pct"] = (np.bincount(nib, minlength=16) / n * 100).tolist()

    chunk_frac, p_hom = homogeneity(msb0)
    out["chunk_msb0"] = chunk_frac
    out["chunk_mean"] = [float(c.astype(float).mean() / 2 ** 32) for c in np.array_split(nonces, 10)]
    out["p_homogeneidad_msb0"] = p_hom
    ranks = np.argsort(np.argsort(nonces.astype(float)))
    r = float(np.corrcoef(ranks, np.arange(n))[0, 1])
    out["spearman_vs_orden"] = (r, norm_p(r * math.sqrt(n - 1)))

    if by and keys is not None and sum(k is not None for k in keys) > n * 0.9:
        k = np.array([x if x is not None else np.nan for x in keys])
        ok = ~np.isnan(k)
        order = np.argsort(k[ok])
        sub = nonces[ok][order]
        out["by"] = by
        out["by_deciles"] = [
            (float(k[ok][order][c[0]]) if len(c) else None,
             float((sub[c] >> np.uint64(31) == 0).mean()), float(sub[c].astype(float).mean() / 2 ** 32))
            for c in np.array_split(np.arange(len(sub)), 10)]

    # sesgo marginal vs dependencia secuencial (70/30 cronologico)
    X = np.hstack([2.0 * B[:-1] - 1, np.ones((n - 1, 1))])
    Y = 2.0 * B[1:] - 1
    cut = int(0.7 * (n - 1))
    W, *_ = np.linalg.lstsq(X[:cut], Y[:cut], rcond=None)
    acc_model = (np.sign(X[cut:] @ W) == Y[cut:]).mean(0)
    base_sign = np.sign(Y[:cut].mean(0))
    acc_base = (Y[cut:] == base_sign).mean(0)
    out["acc_model"], out["acc_baseline"] = float(acc_model.mean()), float(acc_base.mean())
    out["max_gain_over_baseline"] = float((acc_model - acc_base).max())
    out["se_acc"] = math.sqrt(0.25 / len(Y[cut:]))
    return out


def reading(o):
    notes = []
    if o["biased_bits"]:
        notes.append("Hay bits sesgados de forma estable en el archivo: la distribucion marginal NO es uniforme.")
    if o["p_homogeneidad_msb0"] < 1e-3:
        notes.append("El sesgo cambia a lo largo del archivo: compatible con mezcla de epocas o de fuentes.")
    elif o["biased_bits"]:
        notes.append("El sesgo es parecido en todos los tramos: compatible con una propiedad estable de la fuente.")
    gain = o["max_gain_over_baseline"]
    if gain < 4 * o["se_acc"]:
        notes.append("Usar el nonce anterior NO mejora sobre el sesgo marginal: no hay dependencia secuencial detectable.")
    else:
        notes.append("Usar el nonce anterior mejora sobre el sesgo marginal: revisar dependencia secuencial.")
    notes.append("Ojo: un sesgo describe COMO se genero el dato (orden de barrido, chip, epoca); "
                 "no te dice que nonce produce un hash valido.")
    return notes


def show(o):
    print(f"\nNonces: {o['n']:,} | proporcion con bit alto en 0 (nonce < 2^31): {o['frac_below_2_31']:.3f} (uniforme = 0.500)")
    if o["biased_bits"]:
        print("\nBits sesgados (31 = el mas significativo):")
        for b, f, z in o["biased_bits"]:
            print(f"  bit {b:2d}: {f * 100:5.1f}% unos  (z = {z:+.1f})")
    else:
        print("\nSin bits sesgados (|z| > 4).")
    print("\nNibble alto (16 valores; uniforme = 6.2% cada uno):")
    for i, p in enumerate(o["top_nibble_pct"]):
        print(f"  {i:X}: {p:5.1f}% {'#' * int(round(p * 2))}")
    print("\nDeriva en el orden del archivo (10 tramos consecutivos):")
    for i, (f, m) in enumerate(zip(o["chunk_msb0"], o["chunk_mean"]), 1):
        print(f"  tramo {i:2d}: bit alto=0 en {f * 100:5.1f}% | media(nonce/2^32) = {m:.3f}")
    print(f"  homogeneidad entre tramos: p = {o['p_homogeneidad_msb0']:.4g} | "
          f"Spearman nonce~orden: r = {o['spearman_vs_orden'][0]:+.3f} (p = {o['spearman_vs_orden'][1]:.3g})")
    if "by_deciles" in o:
        print(f"\nPor deciles de '{o['by']}' (ordenado por ese campo, no por archivo):")
        for i, (k, f, m) in enumerate(o["by_deciles"], 1):
            print(f"  decil {i:2d} ({o['by']} desde {k:,.0f}): bit alto=0 en {f * 100:5.1f}% | media = {m:.3f}")
    g = o["max_gain_over_baseline"] / o["se_acc"]
    print(f"\nPredictor (70/30 cronologico): solo sesgo marginal = {o['acc_baseline']:.4f} | "
          f"con nonce anterior = {o['acc_model']:.4f}")
    print(f"  mejor ganancia de un bit sobre el sesgo marginal = {g:.1f} desviaciones "
          f"(con 32 bits, ~2.5 es normal por azar; alarma si > 4)")
    print("\nLECTURA:")
    for t in reading(o):
        print(" -", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--field", default="nonce")
    ap.add_argument("--by", help="otro campo numerico del registro (p. ej. height, timestamp)")
    a = ap.parse_args()
    nonces, keys, peek = load(a.file, a.field, a.by)
    print("Primer registro:", json.dumps(peek, ensure_ascii=False)[:300] if isinstance(peek, (dict, list)) else peek)
    if len(nonces) < 200:
        raise SystemExit("Muy pocos nonces validos; revisa --field.")
    show(analyze(nonces, keys, a.by))


if __name__ == "__main__":
    main()
