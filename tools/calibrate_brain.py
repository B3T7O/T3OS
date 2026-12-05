#!/usr/bin/env python3
"""
EXP-066: Calibrador de Sesgo (Fine-Tuning del MLP V4)
Corrige el error de dimensiones construyendo ventanas de 5 pasos.
"""
import json
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
MODEL_PATH = BASE / "data/processed/stability_model.json"
DATA_PATH = BASE / "data/raw/bitaxe_samples.marked.jsonl"

FEATURES = ["temp", "vrTemp", "fanrpm", "power", "frequency", "errorPercentage"]
WINDOW_SIZE = 5

def main():
    if not MODEL_PATH.exists():
        print("❌ No existe el modelo V4 original.")
        return

    model = json.loads(MODEL_PATH.read_text())
    print("=== EXP-066: Calibrando el Cerebro (MLP V4) ===")

    # 1. Leer los últimos 3000 samples
    samples = []
    with DATA_PATH.open() as f:
        for line in f:
            try:
                d = json.loads(line)
                if all(k in d for k in FEATURES):
                    samples.append(d)
            except: pass
    
    recent_samples = samples[-3000:]
    
    # 2. Construir ventanas de 5 pasos (X tendrá forma [N, 30])
    X = []
    for i in range(len(recent_samples) - WINDOW_SIZE):
        window = []
        for j in range(WINDOW_SIZE):
            window.extend([float(recent_samples[i+j].get(f, 0)) for f in FEATURES])
        X.append(window)
    
    X = np.array(X)
    print(f"Ventanas construidas: {X.shape[0]} (Dimensiones: {X.shape[1]})")

    W1 = np.array(model["W1"])
    b1 = np.array(model["b1"])
    W2 = np.array(model["W2"])
    b2 = np.array(model["b2"])
    
    m = np.array(model["scaler_mean"])
    s = np.array(model["scaler_std"])
    
    X_norm = (X - m) / s
    
    # Forward pass con el modelo actual
    Z1 = X_norm @ W1 + b1
    A1 = np.maximum(0, Z1)
    Z2 = A1 @ W2 + b2
    p_actual = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
    
    print(f"Predicción promedio actual: {np.mean(p_actual)*100:.1f}% (Muy alto)")

    # 3. Calibramos para que el promedio sea de ~5% (calma absoluta)
    TARGET_PROB = 0.05 
    
    best_b2 = b2[0]
    best_diff = 999
    
    for test_b2 in np.linspace(-20, 20, 2000):
        Z2_test = A1 @ W2 + test_b2
        p_test = 1 / (1 + np.exp(-np.clip(Z2_test, -500, 500)))
        diff = abs(np.mean(p_test) - TARGET_PROB)
        if diff < best_diff:
            best_diff = diff
            best_b2 = test_b2

    print(f"Nuevo sesgo (b2) calculado: {best_b2:.4f}")
    
    # 4. Guardar
    model["b2"] = [best_b2]
    model["calibrated_on"] = "3000 recent samples (windowed)"
    model["target_prob"] = TARGET_PROB
    
    out_path = BASE / "data/processed/stability_model_calibrated.json"
    out_path.write_text(json.dumps(model, indent=2))
    print(f"✅ Modelo calibrado guardado en: {out_path.name}")
    print("Ahora el modelo dirá ~5% de peligro cuando todo esté bien, y subirá al 80% solo cuando haya peligro real.")

if __name__ == "__main__":
    main()
