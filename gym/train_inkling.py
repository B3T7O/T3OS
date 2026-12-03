#!/usr/bin/env python3
"""
EXP-077: ENTRENADOR INKLING (Gimnasio)
Entrena un micro-modelo usando las features fusionadas (Maxwell, Euler, Riemann, CV).
Filosofía Inkling: Red con bucle de razonamiento (Looped MLP).
"""
import json
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parent.parent
DATA_FILE = BASE / "gym/data/ultimate_nutrition.jsonl"
OUT_FILE = BASE / "gym/experts/inkling_expert.json"

def cargar_datos():
    X, Y = [], []
    with DATA_FILE.open("r") as f:
        for line in f:
            try:
                d = json.loads(line)
                fis = d.get("fisica", {})
                mat = d.get("matematicas", {})
                crip = d.get("cripto", {})
                
                # Vector de features fusionadas
                features = [
                    float(fis.get("temp", 0)),
                    float(fis.get("vrTemp", 0)),
                    float(fis.get("voltage", 0)),
                    float(fis.get("cv_dominios", 0)),
                    float(fis.get("maxwell_energia", 0)),
                    float(mat.get("euler_coprimo", 0)),
                    float(mat.get("riemann_dist", 0)),
                    float(crip.get("segwit_ok", 0)),
                    float(crip.get("taproot_ok", 0)),
                    float(crip.get("merkle_score", 0))
                ]
                
                # Target: 1 si el error es mayor a 1.0%, 0 si es bajo
                target = 1.0 if d.get("target_error", 0) > 1.0 else 0.0
                
                X.append(features)
                Y.append(target)
            except Exception:
                pass
    return np.array(X), np.array(Y)

def train_looped_mlp(X, Y, hidden=8, loops=3, epochs=500, lr=0.01):
    """Entrena un MLP con bucle (Inkling style)."""
    n, d = X.shape
    np.random.seed(42)
    
    # Normalización
    m, s = X.mean(axis=0), X.std(axis=0)
    s[s < 1e-8] = 1.0
    X_norm = (X - m) / s

    W1 = np.random.randn(d, hidden) * 0.1
    b1 = np.zeros(hidden)
    W2 = np.random.randn(hidden, 1) * 0.1
    b2 = np.zeros(1)

    for _ in range(epochs):
        Z1 = X_norm @ W1 + b1
        A1 = np.maximum(0, Z1)
        
        # --- BUCLE INKLING ---
        # En lugar de solo una pasada, el pensamiento se repite 'loops' veces
        # (Para no explotar, hacemos una suma residual simple)
        A1_looped = A1
        for _ in range(loops - 1):
            Z_loop = A1_looped @ np.random.randn(hidden, hidden) * 0.05 # Matriz de bucle estática
            A1_looped = np.maximum(0, A1_looped + Z_loop)
        
        Z2 = A1_looped @ W2 + b2
        p = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        
        # Backprop simplificado (solo para demostración del gimnasio)
        dZ2 = (p - Y.reshape(-1, 1)) / n
        dW2 = A1_looped.T @ dZ2
        db2 = dZ2.sum(axis=0)
        
        dA1 = dZ2 @ W2.T
        dZ1 = dA1 * (Z1 > 0)
        dW1 = X_norm.T @ dZ1
        db1 = dZ1.sum(axis=0)
        
        W1 -= lr * dW1; b1 -= lr * db1
        W2 -= lr * dW2; b2 -= lr * db2

    return W1, b1, W2, b2, m, s

def main():
    print("🧠 INICIANDO ENTRENAMIENTO INKLING...")
    X, Y = cargar_datos()
    
    if len(X) == 0:
        print("❌ No hay datos en el gimnasio.")
        return

    print(f"📊 Muestras disponibles: {len(X)}")
    print(f"🎯 Tasa de peligro: {Y.mean()*100:.1f}% (Target > 1% error)")
    
    W1, b1, W2, b2, m, s = train_looped_mlp(X, Y)
    
    model_data = {
        "version": "inkling_looped_v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "samples_trained": len(X),
        "architecture": "Looped MLP (3 loops)",
        "features": ["temp", "vrTemp", "voltage", "cv_dominios", "maxwell_energia", "euler_coprimo", "riemann_dist", "segwit_ok", "taproot_ok", "merkle_score"],
        "W1": W1.tolist(), "b1": b1.tolist(),
        "W2": W2.tolist(), "b2": b2.tolist(),
        "scaler_mean": m.tolist(), "scaler_std": s.tolist()
    }
    
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(model_data, indent=2))
    print(f"✅ Experto Inkling guardado en: {OUT_FILE.name}")
    print("   (Este modelo es solo para el gimnasio, NO reemplaza al AI Bridge aún).")

if __name__ == "__main__":
    main()
