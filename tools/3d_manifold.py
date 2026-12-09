import matplotlib.pyplot as plt
import json
from pathlib import Path

# Leer los datos del gemelo
ROOT = Path(__file__).resolve().parent.parent
path = ROOT / "gym/state/twin_feed.jsonl"

temps = []
freqs = []
errs = []

with open(path, "r") as f:
    for line in f:
        try:
            d = json.loads(line)
            if d.get('temp') is not None and d.get('freq') is not None and d.get('err') is not None:
                temps.append(d['temp'])
                freqs.append(d['freq'])
                errs.append(d['err'])
        except:
            pass

# Tomar los últimos 500 puntos para no saturar
temps = temps[-500:]
freqs = freqs[-500:]
errs = errs[-500:]

fig = plt.figure(figsize=(10, 7))
ax = fig.add_subplot(111, projection='3d')

# Colorear por error
scatter = ax.scatter(temps, freqs, errs, c=errs, cmap='viridis', s=20, alpha=0.7)

ax.set_xlabel('Temperatura (°C)')
ax.set_ylabel('Frecuencia (MHz)')
ax.set_zlabel('Error (%)')
ax.set_title('Variedad de Estado del Bitaxe (Calabi-Yau Vision)')
fig.colorbar(scatter, label='Error (%)')

plt.savefig("data/processed/manifold_3d.png")
plt.show()
print("✅ Gráfico 3D guardado en data/processed/manifold_3d.png")
