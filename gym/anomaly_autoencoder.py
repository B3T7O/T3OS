#!/usr/bin/env python3
"""
DETECTOR DE ANOMALÍAS DÍA CERO (Autoencoder)
Aprende cómo se ve el sistema cuando está sano.
Si algo no se parece a lo conocido, grita ALERTA.
"""
import json
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GYM_LOG = ROOT / "gym/data/ultimate_nutrition.jsonl"
MODEL_FILE = ROOT / "data/processed/anomaly_autoencoder.json"
ALERT_LOG = ROOT / "data/processed/anomaly_alerts.jsonl"

# Features numéricas que usaremos para detectar anomalías
FEATURES = [
    "fisica.temp", "fisica.vrTemp", "fisica.voltage", "fisica.cv_dominios",
    "fisica.maxwell_energia", "fisica.efficiency_score", "red_y_logica.latency_ms",
    "meta_learner.ape_mean", "meta_learner.referencia_1h",
    "cripto.merkle_score", "target_error"
]

def extract_features(sample):
    """Extrae las features numéricas de una muestra del gimnasio."""
    values = []
    for feat in FEATURES:
        parts = feat.split(".")
        val = sample
        for p in parts:
            if isinstance(val, dict):
                val = val.get(p, 0)
            else:
                val = 0
                break
        try:
            values.append(float(val) if val is not None else 0.0)
        except:
            values.append(0.0)
    return np.array(values, dtype=np.float32)

def load_samples():
    """Carga SOLO las últimas 50 muestras (Modo Ultra-Ligero para 4GB RAM)."""
    if not GYM_LOG.exists():
        return []
    samples = []
    with GYM_LOG.open("r") as f:
        lines = f.readlines()
        # Solo tomamos las últimas 50 para no saturar la RAM
        for line in lines[-50:]:
            try:
                samples.append(json.loads(line.strip()))
            except:
                pass
    return samples

def init_weights():
    """Inicializa los pesos del autoencoder (Xavier initialization)."""
    np.random.seed(42)
    W1 = np.random.randn(11, 4).astype(np.float32) * 0.3
    b1 = np.zeros(4, dtype=np.float32)
    W2 = np.random.randn(4, 2).astype(np.float32) * 0.4
    b2 = np.zeros(2, dtype=np.float32)
    W3 = np.random.randn(2, 4).astype(np.float32) * 0.4
    b3 = np.zeros(4, dtype=np.float32)
    W4 = np.random.randn(4, 11).astype(np.float32) * 0.3
    b4 = np.zeros(11, dtype=np.float32)
    return {"W1": W1, "b1": b1, "W2": W2, "b2": b2,
            "W3": W3, "b3": b3, "W4": W4, "b4": b4}

def forward(x, w):
    """Forward pass del autoencoder con activación ReLU (excepto salida)."""
    z1 = x @ w["W1"] + w["b1"]
    a1 = np.maximum(0, z1)  # ReLU
    z2 = a1 @ w["W2"] + w["b2"]
    a2 = np.maximum(0, z2)  # ReLU (cuello de botella: 2 dims)
    z3 = a2 @ w["W3"] + w["b3"]
    a3 = np.maximum(0, z3)  # ReLU
    out = a3 @ w["W4"] + w["b4"]  # Salida lineal
    return out, {"z1": z1, "a1": a1, "z2": z2, "a2": a2, "z3": z3, "a3": a3}

def train_autoencoder(X, epochs=500, lr=0.01):
    """Entrena el autoencoder solo con datos sanos."""
    w = init_weights()
    mean = X.mean(axis=0)
    std = X.std(axis=0)
    std[std < 1e-6] = 1.0
    X_norm = (X - mean) / std
    
    for epoch in range(epochs):
        # Forward
        out, cache = forward(X_norm, w)
        # Error de reconstrucción (MSE)
        loss = np.mean((out - X_norm) ** 2)
        # Backward simplificado (gradiente directo)
        d_out = 2 * (out - X_norm) / X.shape[0]
        # Layer 4
        dW4 = cache["a3"].T @ d_out
        db4 = d_out.sum(axis=0)
        d_a3 = d_out @ w["W4"].T * (cache["z3"] > 0)
        # Layer 3
        dW3 = cache["a2"].T @ d_a3
        db3 = d_a3.sum(axis=0)
        d_a2 = d_a3 @ w["W3"].T * (cache["z2"] > 0)
        # Layer 2
        dW2 = cache["a1"].T @ d_a2
        db2 = d_a2.sum(axis=0)
        d_a1 = d_a2 @ w["W2"].T * (cache["z1"] > 0)
        # Layer 1
        dW1 = X_norm.T @ d_a1
        db1 = d_a1.sum(axis=0)
        # Update
        w["W1"] -= lr * dW1; w["b1"] -= lr * db1
        w["W2"] -= lr * dW2; w["b2"] -= lr * db2
        w["W3"] -= lr * dW3; w["b3"] -= lr * db3
        w["W4"] -= lr * dW4; w["b4"] -= lr * db4
    
    return w, mean, std

def main():
    print("🛡️ DETECTOR DE ANOMALÍAS DÍA CERO - Iniciando...")
    
    samples = load_samples()
    if len(samples) < 10:
        print(f"⏳ Insuficientes muestras ({len(samples)}). Se necesitan al menos 10 para entrenar.")
        return
    
    # Extraer features
    X = np.array([extract_features(s) for s in samples])
    
    # Filtrar muestras "sanas" (target_error < 1.5% para entrenamiento)
    errors = X[:, -1]  # target_error es la última feature
    healthy_mask = errors < 1.5
    X_healthy = X[healthy_mask]
    
    if len(X_healthy) < 5:
        print(f"⚠️ Muy pocas muestras sanas ({len(X_healthy)}). Usando todas las muestras.")
        X_healthy = X
    
    print(f"   📊 Muestras totales: {len(X)} | Muestras sanas: {len(X_healthy)}")
    
    # Entrenar autoencoder
    print("   🧠 Entrenando autoencoder (116 parámetros)...")
    weights, mean, std = train_autoencoder(X_healthy, epochs=500, lr=0.01)
    
    # Calcular errores de reconstrucción en datos sanos (para umbral)
    X_norm = (X_healthy - mean) / std
    reconstructed, _ = forward(X_norm, weights)
    recon_errors = np.mean((reconstructed - X_norm) ** 2, axis=1)
    
    # Umbral dinámico: percentil 95 de errores sanos + margen
    threshold = float(np.percentile(recon_errors, 95) * 2.0)
    threshold = max(threshold, 0.5)  # Piso mínimo
    
    # Evaluar la muestra MÁS RECIENTE
    latest = samples[-1]
    x_latest = extract_features(latest)
    x_latest_norm = (x_latest - mean) / std
    recon_latest, _ = forward(x_latest_norm.reshape(1, -1), weights)
    error_latest = float(np.mean((recon_latest - x_latest_norm) ** 2))
    
    is_anomaly = error_latest > threshold
    
    # Guardar modelo
    model = {
        "weights": {k: v.tolist() for k, v in weights.items()},
        "mean": mean.tolist(),
        "std": std.tolist(),
        "threshold": threshold,
        "trained_on": len(X_healthy),
        "features": FEATURES,
        "timestamp": str(Path("/dev/null").__class__.__name__)
    }
    from datetime import datetime, timezone
    model["timestamp"] = datetime.now(timezone.utc).isoformat()
    
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    MODEL_FILE.write_text(json.dumps(model, indent=2))
    
    # Si es anomalía, registrar alerta
    if is_anomaly:
        alert = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": round(error_latest, 4),
            "threshold": round(threshold, 4),
            "severity": "ALTA" if error_latest > threshold * 2 else "MEDIA",
            "sample_features": {f: round(float(v), 4) for f, v in zip(FEATURES, x_latest)}
        }
        ALERT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with ALERT_LOG.open("a") as f:
            f.write(json.dumps(alert) + "\n")
        print(f"🚨 ¡ALERTA DÍA CERO! Error reconstrucción: {error_latest:.4f} (umbral: {threshold:.4f})")
        print(f"   ⚠️ El sistema detectó un estado que NO se parece a lo conocido.")
    else:
        print(f"✅ Sistema NORMAL. Error reconstrucción: {error_latest:.4f} (umbral: {threshold:.4f})")
    
    print(f"💾 Modelo guardado en {MODEL_FILE.name} (116 parámetros)")

if __name__ == "__main__":
    main()
