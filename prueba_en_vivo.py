import json
import urllib.request
import numpy as np
from collections import deque

print("🔗 Conectando al Bitaxe en tiempo real...")
try:
    with urllib.request.urlopen('http://192.168.18.45/api/system/info', timeout=5) as r:
        live_data = json.loads(r.read())
    print("✅ Datos recibidos.")
except Exception as e:
    print(f"❌ No se pudo conectar al Bitaxe: {e}")
    exit(1)

# 1. Extraer características en vivo (Mapeo inteligente)
temp = float(live_data.get('temp', 0))
# Usamos coreVoltageActual (mV) que es lo que el modelo aprendió como 'voltage'
voltage = float(live_data.get('coreVoltageActual', live_data.get('voltage', 0))) 
error = float(live_data.get('errorPercentage', 0))

# Calcular CV (Coeficiente de Variación) de los dominios en vivo
domains = live_data.get('hashrateMonitor', {}).get('asics', [{}])[0].get('domains', [0, 0, 0, 0])
if len(domains) == 4 and sum(domains) > 0:
    mean_dom = np.mean(domains)
    std_dom = np.std(domains)
    cv = (std_dom / mean_dom) * 100
else:
    cv = 0.0

# Para 'avalanche', como es una comparación con el hash anterior, 
# usamos un valor neutro (50%) si no tenemos el histórico inmediato en este script simple.
avalanche = 50.0 
is_desbalance = 1.0 if cv > 8.0 else 0.0  # Umbral heurístico de desbalance

print(f"\n📊 ESTADO EN VIVO:")
print(f"   Temp: {temp}°C | Volt: {voltage}mV | Error: {error}%")
print(f"   Dominios: {domains} -> CV: {cv:.2f}%")

# 2. Cargar el cerebro del Gemelo V2
try:
    with open('data/processed/shadow_model_v2.json', 'r') as f:
        model = json.load(f)
    W1 = np.array(model['W1']); b1 = np.array(model['b1'])
    W2 = np.array(model['W2']); b2 = np.array(model['b2'])
    m = np.array(model['scaler_mean']); s = np.array(model['scaler_std'])
    window_size = model.get('window_size', 5)
except Exception as e:
    print(f"❌ Error cargando el modelo: {e}")
    exit(1)

# 3. Simular la ventana de memoria (usamos el valor actual 5 veces para una instantánea)
features = [temp, voltage, error, cv, avalanche, is_desbalance]
memory = deque([features] * window_size, maxlen=window_size)

# 4. Forward Pass del Gemelo
X = np.array([item for sublist in memory for item in sublist])
X_norm = (X - m) / s
Z1 = X_norm @ W1 + b1
A1 = np.maximum(0, Z1)
Z2 = A1 @ W2 + b2

pred_matrix = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
prob_inestabilidad = float(pred_matrix.item())

# 5. Veredicto Final
print("\n" + "="*50)
print("🧠 VEREDICTO DEL GEMELO V2 (Shadow Twin)")
print("="*50)
print(f"Probabilidad de Inestabilidad/Desbalance: {prob_inestabilidad:.1%}")

if prob_inestabilidad < 0.15:
    print("✅ ESTADO: ÓPTIMO Y ESTABLE")
    print("   El sistema opera dentro de parámetros físicos seguros.")
elif prob_inestabilidad < 0.40:
    print("⚠️ ESTADO: PRECAUCIÓN")
    print("   Se detectan leves signos de desbalance. Monitorear de cerca.")
else:
    print("🚨 ESTADO: ALERTA DE INESTABILIDAD")
    print("   Recomendación: Considerar bajar la frecuencia 5-10 MHz o mejorar ventilación.")
print("="*50)
