#!/usr/bin/env python3
"""EXP-062: V4 + Datos de Red (WiFi y Pool) para ver si mejora el F1."""
import json
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
OUT = BASE / "data/processed/shadow_learner_v7_net"

WINDOW_SIZE = 5
LOOKAHEAD = 5
# Añadimos wifiRSSI y poolDifficulty al combo
FEATURES = ["temp", "vrTemp", "fanrpm", "power", "frequency", "errorPercentage", "wifiRSSI", "poolDifficulty"]

def load_data():
    samples = []
    with DATA.open() as f:
        for line in f:
            try:
                d = json.loads(line)
                if all(k in d for k in FEATURES):
                    samples.append(d)
            except: pass
    return samples

def build_sequences(samples):
    X, Y = [], []
    n = len(samples)
    for i in range(n - WINDOW_SIZE - LOOKAHEAD):
        window = []
        for j in range(WINDOW_SIZE):
            # Normalizamos el poolDifficulty (es muy grande) y el RSSI (es negativo)
            row = []
            for f in FEATURES:
                val = float(samples[i+j].get(f, 0))
                if f == "poolDifficulty": val = val / 1000.0
                if f == "wifiRSSI": val = (val + 100) / 50.0
                row.append(val)
            window.extend(row)
        X.append(window)
        future_errors = [float(samples[i+WINDOW_SIZE+k].get("errorPercentage", 0)) for k in range(LOOKAHEAD)]
        Y.append(1.0 if max(future_errors) > 1.0 else 0.0)
    return np.array(X), np.array(Y)

def train_mlp(X, Y, epochs=300, lr=0.02):
    n, d = X.shape
    np.random.seed(42)
    W1 = np.random.randn(d, 16) * 0.1; b1 = np.zeros(16)
    W2 = np.random.randn(16, 1) * 0.1; b2 = np.zeros(1)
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

def predict(X, model):
    W1, b1, W2, b2, m, s = model
    X_norm = (X - m) / s
    return 1 / (1 + np.exp(-np.clip(np.maximum(0, X_norm @ W1 + b1) @ W2 + b2, -500, 500))).flatten()

def main():
    print("=== EXP-062: V4 con Visión de Red ===")
    samples = load_data()
    X, Y = build_sequences(samples)
    n = len(Y)
    a = int(n * 0.85)
    
    model = train_mlp(X[:a], Y[:a])
    probs = predict(X[a:], model)
    
    yp = (probs > 0.5).astype(int)
    tp = ((yp == 1) & (Y[a:] == 1)).sum(); fp = ((yp == 1) & (Y[a:] == 0)).sum()
    fn = ((yp == 0) & (Y[a:] == 1)).sum()
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    f1_new = 2 * prec * rec / max(prec + rec, 1e-10)
    
    print(f"F1 del V4 actual (Hardware): 0.9165")
    print(f"F1 del V4 + Red (EXP-062):   {f1_new:.4f}")
    
    if f1_new > 0.9215: # Si supera por 0.5%
        print("🎉 ¡La red era la clave! Guardando modelo mejorado...")
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "v7_net_report.json").write_text(json.dumps({"f1": f1_new, "features": FEATURES}))
    else:
        print("⚠️ La red no aportó suficiente. El hardware solo ya era muy predictivo.")

if __name__ == "__main__":
    main()
