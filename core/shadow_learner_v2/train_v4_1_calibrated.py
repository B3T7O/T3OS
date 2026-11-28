#!/usr/bin/env python3
"""
EXP-065: MLP V4.1 - Modelo Calibrado (Anti-Paranoia)
Entrena el modelo solo con datos recientes (últimos 15,000 samples) 
para que las predicciones reflejen la estabilidad actual del hardware.
"""
import json
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
OUT = BASE / "data/processed/shadow_learner_v4_1"

WINDOW_SIZE = 5
LOOKAHEAD = 5
FEATURES = ["temp", "vrTemp", "fanrpm", "power", "frequency", "errorPercentage"]

def load_recent_data():
    """Lee el archivo y se queda solo con los últimos 15,000 registros."""
    samples = []
    with DATA.open() as f:
        for line in f:
            try:
                d = json.loads(line)
                if all(k in d for k in FEATURES):
                    samples.append(d)
            except: pass
    # Solo los últimos 15k (aprox últimos 3-4 días)
    return samples[-15000:]

def build_sequences(samples):
    X, Y = [], []
    n = len(samples)
    for i in range(n - WINDOW_SIZE - LOOKAHEAD):
        window = []
        for j in range(WINDOW_SIZE):
            window.extend([float(samples[i+j].get(f, 0)) for f in FEATURES])
        X.append(window)
        future_errors = [float(samples[i+WINDOW_SIZE+k].get("errorPercentage", 0)) for k in range(LOOKAHEAD)]
        Y.append(1.0 if max(future_errors) > 1.5 else 0.0)
    return np.array(X), np.array(Y)

def train_mlp(X, Y, epochs=300, lr=0.01):
    n, d = X.shape
    np.random.seed(42)
    W1 = np.random.randn(d, 12) * 0.1; b1 = np.zeros(12)
    W2 = np.random.randn(12, 1) * 0.1; b2 = np.zeros(1)
    m, s = X.mean(axis=0), X.std(axis=0); s[s < 1e-8] = 1.0
    X_norm = (X - m) / s
    for _ in range(epochs):
        Z1 = X_norm @ W1 + b1; A1 = np.maximum(0, Z1); Z2 = A1 @ W2 + b2
        p = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        dZ2 = (p - Y.reshape(-1, 1)) / n
        dW2 = A1.T @ dZ2; db2 = dZ2.sum(axis=0)
        dA1 = dZ2 @ W2.T; dZ1 = dA1 * (Z1 > 0)
        W1 -= lr * (X_norm.T @ dZ1); b1 -= lr * dZ1.sum(axis=0)
        W2 -= lr * dW2; b2 -= lr * db2
    return W1, b1, W2, b2, m, s

def main():
    print("=== EXP-065: Entrenando Modelo Calibrado (V4.1) ===")
    samples = load_recent_data()
    print(f"Muestras recientes usadas: {len(samples)}")
    
    X, Y = build_sequences(samples)
    print(f"Tasa de error en estos datos: {Y.mean()*100:.2f}% (antes era 36%)")
    
    n = len(Y)
    a = int(n * 0.85)
    model = train_mlp(X[:a], Y[:a])
    
    # Evaluar
    X_te = X[a:]
    Y_te = Y[a:]
    W1, b1, W2, b2, m, s = model
    X_norm = (X_te - m) / s
    p = 1 / (1 + np.exp(-np.clip(np.maximum(0, X_norm @ W1 + b1) @ W2 + b2, -500, 500)))
    
    yp = (p > 0.5).astype(int)
    tp = ((yp == 1) & (Y_te == 1)).sum(); fp = ((yp == 1) & (Y_te == 0)).sum()
    fn = ((yp == 0) & (Y_te == 1)).sum()
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-10)

    print(f"\nF1 en Test (V4.1 Calibrado): {f1:.4f}")
    
    # Guardar si es decente
    if f1 > 0.60:
        model_data = {
            "W1": W1.tolist(), "b1": b1.tolist(), "W2": W2.tolist(), "b2": b2.tolist(),
            "scaler_mean": m.tolist(), "scaler_std": s.tolist(),
            "features": FEATURES, "window_size": WINDOW_SIZE, "version": "v4.1_calibrated"
        }
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "stability_model_v4_1.json").write_text(json.dumps(model_data, indent=2))
        print("✅ Modelo V4.1 guardado. Ahora es menos paranoico.")
    else:
        print("⚠️ El modelo no superó el umbral mínimo de 0.60.")

if __name__ == "__main__":
    main()
