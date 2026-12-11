#!/usr/bin/env python3
"""Sugiere PQ_FFT_THRESHOLD a partir de la distribución real de ratios.
Regla robusta: max(p99, mediana + 6*MAD) + 10% de margen."""
import json, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
path = ROOT / "data" / "processed" / "pq_fft_audit.jsonl"
if not path.exists():
    sys.exit(f"Aún no hay datos: {path}\nDeja correr el bridge con el sello activo y vuelve con ≥200 muestras.")

ratios = []
for line in path.read_text(encoding="utf-8").splitlines():
    try:
        ratios.append(json.loads(line)["verdict"]["ratio"])
    except Exception:
        continue

n = len(ratios)
if n < 200:
    sys.exit(f"Muestras: {n}/200 — sigue acumulando (umbral actual 2.5 en vigor).")

med = statistics.median(ratios)
mad = statistics.median(abs(x - med) for x in ratios)
p99 = sorted(ratios)[int(0.99 * n)]
print(f"n={n} | mediana={med:.3f} | MAD={mad:.3f} | p99={p99:.3f}")
print(f"→ PQ_FFT_THRESHOLD = {round(max(p99, med + 6 * mad) * 1.1, 2)}")
print("⚠️ Revisa antes si el período incluye incidentes reales de fraude (inflarían el p99).")
