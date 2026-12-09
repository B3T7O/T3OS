import json
import matplotlib.pyplot as plt
import numpy as np
import math
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent

# --- 1. Cargar los nonces ---
nonces = []
path_nonces = ROOT / "data/processed/nonces_10k.json"
if path_nonces.exists():
    with open(path_nonces, "r") as f:
        raw_data = json.load(f)
        
    for item in raw_data:
        val = None
        if isinstance(item, dict):
            # Buscar la clave del nonce en el diccionario
            for key in ("nonce", "Nonce", "nonce_hex", "n"):
                if key in item:
                    val = item[key]
                    break
        else:
            val = item
            
        if val is not None:
            if isinstance(val, str):
                # Si es string hexadecimal o decimal
                if 'x' in val.lower():
                    nonces.append(int(val, 16))
                else:
                    nonces.append(int(val))
            else:
                nonces.append(int(val))

print(f"✅ Cargados {len(nonces)} nonces válidos.")

# --- 2. Mapa de nonces (x = 16 bits altos, y = 16 bits bajos) ---
xs = [n >> 16 for n in nonces]
ys = [n & 0xFFFF for n in nonces]

plt.figure(figsize=(8, 6))
plt.scatter(xs, ys, s=1, alpha=0.5, color='purple')
plt.title("Mapa de Nonces del Bitaxe (32 bits -> 2x16 bits)")
plt.xlabel("16 bits Altos (x)")
plt.ylabel("16 bits Bajos (y)")
plt.grid(True, alpha=0.3)
plt.savefig("data/processed/mapa_nonces.png")
plt.show()

# --- 3. Test de Primalidad (Rápido) ---
def es_primo(n):
    if n < 2: return False
    if n in (2, 3): return True
    if n % 2 == 0 or n % 3 == 0: return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True

primos = sum(1 for n in nonces if es_primo(n))
if len(nonces) > 0:
    print(f"🔢 Primos encontrados: {primos} de {len(nonces)} ({primos/len(nonces)*100:.2f}%)")

# --- 4. Hitos (0% error) y correlación temporal ---
path_hitos = ROOT / "data/processed/perfect_shares.jsonl"
hitos_por_hora = {}
if path_hitos.exists():
    with open(path_hitos, "r") as f:
        for line in f:
            try:
                d = json.loads(line)
                ts = d.get("timestamp")
                if ts:
                    hora = datetime.fromisoformat(ts.replace('Z', '+00:00')).hour
                    hitos_por_hora[hora] = hitos_por_hora.get(hora, 0) + 1
            except:
                pass

if hitos_por_hora:
    horas = sorted(hitos_por_hora.keys())
    counts = [hitos_por_hora[h] for h in horas]
    plt.figure(figsize=(10, 5))
    plt.bar(horas, counts, color='gold')
    plt.title("Distribución de Hitos (0.00% Error) por Hora del Día")
    plt.xlabel("Hora del Día")
    plt.ylabel("Cantidad de Hitos")
    plt.xticks(range(0, 24))
    plt.grid(axis='y', alpha=0.5)
    plt.savefig("data/processed/hitos_por_hora.png")
    plt.show()
    print("✅ Gráfico de hitos por hora guardado.")
else:
    print("⚠️ No se encontraron hitos con timestamp válido.")
