import json
import math
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed"

def read(name):
    path = DATA / name
    with path.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]

signals = read("prospective_signals.jsonl")
outcomes = read("prospective_outcomes.jsonl")

signal_map = {x["signal_id"]: x for x in signals}

pairs = [
    (signal_map[o["signal_id"]], o)
    for o in outcomes
    if o.get("signal_id") in signal_map
    and isinstance(o.get("post_change_pct"), (int, float))
    and math.isfinite(o["post_change_pct"])
]

pairs.sort(key=lambda x: x[1].get("evaluated_at", ""))

print("=== SHADOW DATA AUDIT ===")
print("Pares válidos:", len(pairs))
print("Señales:", len(signals))
print("Resultados:", len(outcomes))

print("\n=== VARIABLES ===")
for key in pairs[0][0]:
    print(key)

print("\n=== VARIABLES FALTANTES ===")
for key in pairs[0][0]:
    missing = sum(
        s.get(key) is None
        for s, o in pairs
    )
    print(key, missing)

print("\n=== DISTRIBUCIÓN ===")
print(Counter(
    "positivo" if o["post_change_pct"] > 3
    else "negativo" if o["post_change_pct"] < -3
    else "neutral"
    for s, o in pairs
))

print("\n=== PARTICIÓN CRONOLÓGICA ===")
n = len(pairs)
print("Entrenamiento:", int(n * 0.70))
print("Validación:", int(n * 0.15))
print("Prueba:", n - int(n * 0.85))

print("\n=== PRIMER Y ÚLTIMO REGISTRO ===")
print(pairs[0][1]["evaluated_at"])
print(pairs[-1][1]["evaluated_at"])

print("\nAuditoría terminada. Sin modificaciones.")
