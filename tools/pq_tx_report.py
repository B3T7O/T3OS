#!/usr/bin/env python3
"""
tools/pq_tx_report.py  (EXP-083)
Reporte de preparacion poscuantica: cuanto crece una transaccion Bitcoin si
la firma ECDSA/Schnorr se cambia por un esquema poscuantico, y cuantas caben
por bloque.

MODELO (simplificado, SegWit): vsize = overhead + entradas*41 + witness/4 + salidas*tam_salida
  - overhead 10.5 vB, entrada sin witness 41 B, witness = 1 + (len+firma) + (len+clave)
  - salida: P2WPKH 31 B, P2TR 43 B, hash de 32 B (estilo P2WSH) 43 B para esquemas PQ
  - capacidad de bloque: 1,000,000 vB (4,000,000 WU)
Hipotesis: las firmas PQ irian en el witness (descuento x4). Hoy NO existe un tipo
de salida estandar que lo permita; es un ejercicio de dimensionamiento.
Los tamanos de FIPS 204/205 y Falcon son de memoria: verificalos contra la norma.

Uso:
  python3 tools/pq_tx_report.py                   # 1 entrada, 2 salidas
  python3 tools/pq_tx_report.py --inputs 3 --outputs 2
  python3 tools/pq_tx_report.py --json data/processed/pq_readiness.json
"""
import argparse
import json
import math
import time
from dataclasses import dataclass, asdict

BLOCK_VB = 1_000_000
OVERHEAD_VB = 10.5
IN_NONWIT = 41


def varint(n):
    return 1 if n < 253 else 3


def xmss_sig_bytes(height, w16_len=67, n=32):
    """Misma formula que la clase XMSS de gym/quantum_colibri_router_v4.py."""
    return 4 + w16_len * n + height * n


@dataclass
class Scheme:
    name: str
    pk: int
    sig: int
    out_bytes: int
    pq_safe: bool
    stateful: bool = False
    note: str = ""


SCHEMES = [
    Scheme("ECDSA (P2WPKH, hoy)", 33, 72, 31, False, note="roto por Shor"),
    Scheme("Schnorr (P2TR, hoy)", 0, 64, 43, False, note="roto por Shor; sin pk en witness"),
    Scheme("Falcon-512", 897, 666, 43, True, note="retículos; firma delicada de implementar"),
    Scheme("ML-DSA-44 (Dilithium2)", 1312, 2420, 43, True, note="retículos; FIPS 204"),
    Scheme("ML-DSA-65 (Dilithium3)", 1952, 3309, 43, True, note="retículos; FIPS 204"),
    Scheme("XMSS-like h=10 (esta impl.)", 64, xmss_sig_bytes(10), 43, True, True, "1024 firmas/clave; CON ESTADO"),
    Scheme("SLH-DSA-128s (SPHINCS+)", 32, 7856, 43, True, note="solo hashes; sin estado; FIPS 205"),
    Scheme("SLH-DSA-128f (SPHINCS+)", 32, 17088, 43, True, note="solo hashes; firma rapida, mas grande"),
]


def witness_wu(s: Scheme):
    w = 1 + varint(s.sig) + s.sig
    if s.pk:
        w += varint(s.pk) + s.pk
    return w


def vsize(s: Scheme, n_in=1, n_out=2):
    return math.ceil(OVERHEAD_VB + n_in * IN_NONWIT + n_in * witness_wu(s) / 4 + n_out * s.out_bytes)


def build(n_in=1, n_out=2):
    base = vsize(SCHEMES[0], n_in, n_out)
    rows = []
    for s in SCHEMES:
        v = vsize(s, n_in, n_out)
        rows.append({
            "scheme": s.name, "pq_safe": s.pq_safe, "stateful": s.stateful,
            "pk_bytes": s.pk, "sig_bytes": s.sig, "vsize": v,
            "x_vs_ecdsa": round(v / base, 2),
            "tx_per_block": BLOCK_VB // v,
            "note": s.note,
        })
    return {"model": "segwit-simplificado", "inputs": n_in, "outputs": n_out,
            "block_vb": BLOCK_VB, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}


def print_report(rep):
    print(f"\nTransaccion de {rep['inputs']} entrada(s) y {rep['outputs']} salida(s) | bloque = {rep['block_vb']:,} vB")
    print(f"{'Esquema':30s}{'PQ':>4s}{'vB':>8s}{'x ECDSA':>9s}{'tx/bloque':>11s}  Nota")
    for r in rep["rows"]:
        print(f"{r['scheme']:30s}{'si' if r['pq_safe'] else 'NO':>4s}{r['vsize']:8d}"
              f"{r['x_vs_ecdsa']:9.2f}{r['tx_per_block']:11,d}  {r['note']}")
    base = rep["rows"][0]["tx_per_block"]
    pq = [r for r in rep["rows"] if r["pq_safe"]]
    best, worst = max(pq, key=lambda r: r["tx_per_block"]), min(pq, key=lambda r: r["tx_per_block"])
    print(f"\nCapacidad de bloque vs ECDSA: mejor PQ = {best['scheme']} ({best['tx_per_block'] / base:.0%}), "
          f"peor = {worst['scheme']} ({worst['tx_per_block'] / base:.0%}).")
    print("Aviso: modelo simplificado, firmas en witness, sin tipo de salida PQ estandar hoy.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", type=int, default=1)
    ap.add_argument("--outputs", type=int, default=2)
    ap.add_argument("--json", help="ruta donde guardar el reporte en JSON")
    a = ap.parse_args()
    rep = build(a.inputs, a.outputs)
    print_report(rep)
    if a.json:
        import os
        os.makedirs(os.path.dirname(a.json) or ".", exist_ok=True)
        with open(a.json, "w") as f:
            json.dump(rep, f, indent=2, ensure_ascii=False)
        print(f"\nJSON guardado en {a.json}")


if __name__ == "__main__":
    main()
