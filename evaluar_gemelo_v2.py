import json
import numpy as np
from collections import deque

print("🔍 INICIANDO EXAMEN FINAL DEL GEMELO V2 (Corrección de Matrices)...")

try:
    with open('data/processed/shadow_model_v2.json', 'r') as f:
        model = json.load(f)
except Exception as e:
    print('❌ Error cargando modelo:', e)
    exit(1)

W1 = np.array(model['W1']); b1 = np.array(model['b1'])
W2 = np.array(model['W2']); b2 = np.array(model['b2'])
m = np.array(model['scaler_mean']); s = np.array(model['scaler_std'])
window_size = model.get('window_size', 5)

memory = deque(maxlen=window_size)
total = 0
errors = 0.0
errores_detectados = 0

with open('data/processed/shadow_quantum_evaluation.jsonl', 'r') as f:
    lines = f.readlines()[-1000:]
    
    for i, line in enumerate(lines):
        try:
            d = json.loads(line)
            
            temp = float(d.get('temp', 0))
            voltage = float(d.get('voltage', 0))
            error = float(d.get('error', 0))
            cv = float(d.get('cv', 0))
            avalanche = float(d.get('avalanche', 0))
            is_desbalance = 1.0 if 'Desbalance' in str(d.get('tipo_pico', '')) else 0.0
            
            features = [temp, voltage, error, cv, avalanche, is_desbalance]
            memory.append(features)
            
            if len(memory) == window_size:
                X = np.array([item for sublist in memory for item in sublist])
                X_norm = (X - m) / s
                Z1 = X_norm @ W1 + b1
                A1 = np.maximum(0, Z1)
                Z2 = A1 @ W2 + b2
                
                # --- LA CORRECCIÓN CLAVE ---
                # Usamos .item() para extraer el número puro de la matriz, sin importar su forma
                pred_matrix = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
                pred = float(pred_matrix.item())
                # ---------------------------
                
                target = 1.0 if error > 1.0 else 0.0
                errors += abs(pred - target)
                total += 1
                
        except Exception as e:
            errores_detectados += 1
            if errores_detectados <= 3:
                print(f"⚠️ Error en línea {i}: {e}")
            continue

if total > 0:
    mae = errors / total
    print(f'\n🦾 EXAMEN FINAL: {total} ventanas evaluadas exitosamente.')
    print(f'📉 Error Absoluto Medio (MAE): {mae:.4f}')
    print(f'⚠️ Líneas omitidas: {errores_detectados}')
    print('-' * 60)
    if mae < 0.15:
        print('🏆 ¡APROBADO CON HONORES! El gemelo V2 domina la física del sistema.')
    elif mae < 0.25:
        print('✅ APROBADO. El gemelo V2 es funcional y muy superior al anterior.')
    else:
        print('⚠️ NECESITA MÁS AJUSTES.')
else:
    print('❌ No se pudieron procesar muestras.')
