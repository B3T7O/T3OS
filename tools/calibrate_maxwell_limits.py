#!/usr/bin/env python3
"""
Calibración de límites de Maxwell según datos reales del hardware.
Analiza shadow_evaluation.jsonl para encontrar la relación real entre
temperatura, voltaje estimado y error.
"""
import json
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA_FILE = BASE / "data" / "processed" / "shadow_evaluation.jsonl"
CONFIG_FILE = BASE / "data" / "processed" / "maxwell_calibration.json"

def calibrate_maxwell():
    print("🔬 Iniciando calibración de Maxwell...")
    
    if not DATA_FILE.exists():
        print(f"⚠️ Archivo no encontrado: {DATA_FILE}")
        return
    
    # 1. Cargar datos
    temps, vr_temps, errors = [], [], []
    with open(DATA_FILE, 'r') as f:
        for line in f:
            try:
                d = json.loads(line)
                temps.append(d.get("temp", 50.0))
                vr_temps.append(d.get("vrTemp", 60.0))
                errors.append(d.get("err", 0.0))
            except json.JSONDecodeError:
                continue
    
    T = np.array(temps)
    VR = np.array(vr_temps)
    E = np.array(errors)
    
    if len(T) < 50:
        print(f"⚠️ Solo {len(T)} muestras. Necesitas al menos 50 para calibrar.")
        return
    
    print(f"   Cargadas {len(T)} muestras.")
    
    # 2. Estimar voltaje basado en VRM temp (modelo lineal simple)
    # V ≈ 1.2 + (VRM - 50) * 0.01
    V = 1.2 + (VR - 50) * 0.01
    
    # 3. Calcular la relación real entre calor generado y error
    # Calor ∝ V^2 * ΔT (donde ΔT = temp - ambient)
    ambient = 25.0  # Temperatura ambiente asumida
    delta_T = T - ambient
    heat_proxy = (V ** 2) * delta_T
    
    # 4. Encontrar la constante C_thermal que mejor explica el error
    # Error ≈ C_thermal * heat_proxy + offset
    # Usamos regresión lineal simple
    coeffs = np.polyfit(heat_proxy, E, 1)
    C_thermal_real = coeffs[0]
    offset = coeffs[1]
    
    # 5. Calcular métricas de calidad
    pred_E = np.polyval(coeffs, heat_proxy)
    mse = np.mean((E - pred_E) ** 2)
    r_squared = 1 - (np.sum((E - pred_E) ** 2) / np.sum((E - np.mean(E)) ** 2))
    
    print(f"\n📊 Resultados de la calibración:")
    print(f"   Constante C_thermal real: {C_thermal_real:.6f}")
    print(f"   Offset: {offset:.6f}")
    print(f"   MSE (Error Cuadrático Medio): {mse:.6f}")
    print(f"   R² (Coeficiente de determinación): {r_squared:.4f}")
    
    # 6. Calcular umbrales de estrés óptimos
    # Basado en percentiles de los datos reales
    temp_75 = np.percentile(T, 75)
    temp_95 = np.percentile(T, 95)
    vr_75 = np.percentile(VR, 75)
    vr_95 = np.percentile(VR, 95)
    
    print(f"\n🌡️ Umbrales de temperatura observados:")
    print(f"   Temp 75%: {temp_75:.1f}°C")
    print(f"   Temp 95%: {temp_95:.1f}°C")
    print(f"   VRM 75%: {vr_75:.1f}°C")
    print(f"   VRM 95%: {vr_95:.1f}°C")
    
    # 7. Guardar configuración calibrada
    calibration = {
        "C_thermal": float(C_thermal_real),
        "offset": float(offset),
        "mse": float(mse),
        "r_squared": float(r_squared),
        "ambient_temp": ambient,
        "temp_thresholds": {
            "normal": float(temp_75),
            "warning": float(temp_95)
        },
        "vrm_thresholds": {
            "normal": float(vr_75),
            "warning": float(vr_95)
        },
        "samples_used": len(T)
    }
    
    with open(CONFIG_FILE, 'w') as f:
        json.dump(calibration, f, indent=2)
    
    print(f"\n✅ Configuración calibrada guardada en: {CONFIG_FILE}")
    print(f"   Ahora el sistema usará estos valores reales en lugar de los genéricos.")

if __name__ == "__main__":
    calibrate_maxwell()
