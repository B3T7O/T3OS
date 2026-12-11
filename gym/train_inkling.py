#!/usr/bin/env python3
"""
EXP-077: ENTRENADOR INKLING (Gimnasio) - VERSIÓN OPTIMIZADA
Entrena un micro-modelo usando las features fusionadas.
Mejora: La matriz del bucle (W_loop) ahora es aprendible, no aleatoria.
"""
import json
import numpy as np
from pathlib import Path
from datetime import datetime, timezone
from datetime import datetime as _dt, timezone as _tz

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
                
                features = [
                    float(fis.get("temp", 0)),
                    float(fis.get("vrTemp", 0)),
                    float(fis.get("voltage", 0)),
                    float(fis.get("cv_dominios", 0)),
                    float(fis.get("maxwell_energia", 0)),
                    float(mat.get("euler_coprimo", 0)), # Booleano se convierte en 1.0 o 0.0 (Correcto)
                    float(mat.get("riemann_dist", 0)),
                    float(crip.get("segwit_ok", 0)),
                    float(crip.get("taproot_ok", 0)),
                    float(crip.get("merkle_score", 0))
                ]
                target = 1.0 if d.get("target_error", 0) > 1.0 else 0.0
                X.append(features)
                Y.append(target)
            except Exception:
                pass
    return np.array(X), np.array(Y)

def train_looped_mlp(X, Y, hidden=8, loops=3, epochs=500, lr=0.01):
    n, d = X.shape
    np.random.seed(42)
    
    m, s = X.mean(axis=0), X.std(axis=0)
    s[s < 1e-8] = 1.0
    X_norm = (X - m) / s

    W1 = np.random.randn(d, hidden) * 0.1
    b1 = np.zeros(hidden)
    W2 = np.random.randn(hidden, 1) * 0.1
    b2 = np.zeros(1)
    
    # MEJORA: W_loop ahora es un parámetro que se inicializa una vez y se actualiza
    W_loop = np.random.randn(hidden, hidden) * 0.05 

    for epoch in range(epochs):
        Z1 = X_norm @ W1 + b1
        A1 = np.maximum(0, Z1)
        
        A1_looped = A1
        for _ in range(loops - 1):
            Z_loop = A1_looped @ W_loop
            A1_looped = np.maximum(0, A1_looped + Z_loop) # Suma residual
        
        Z2 = A1_looped @ W2 + b2
        p = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        
        # Backpropagation
        dZ2 = (p - Y.reshape(-1, 1)) / n
        dW2 = A1_looped.T @ dZ2
        db2 = dZ2.sum(axis=0)
        
        dA1 = dZ2 @ W2.T
        dZ1 = dA1 * (Z1 > 0)
        dW1 = X_norm.T @ dZ1
        db1 = dZ1.sum(axis=0)
        
        # Gradiente aproximado para la matriz de bucle (aprende a razonar)
        dW_loop = (A1.T @ (dA1 * (A1_looped > 0))) / n
        
        W1 -= lr * dW1; b1 -= lr * db1
        W2 -= lr * dW2; b2 -= lr * db2
        W_loop -= lr * dW_loop # Actualización clave

    # Calcular precisión final para saber si el gemelo aprendió
    preds = (p > 0.5).astype(float)
    accuracy = np.mean(preds.flatten() == Y)
    
    return W1, b1, W2, b2, W_loop, m, s, accuracy

def main():
    print("🧠 INICIANDO ENTRENAMIENTO INKLING (Gimnasio)...")
    X, Y = cargar_datos()
    
    if len(X) == 0:
        print("❌ No hay datos en el gimnasio. Ejecuta data_fusion.py primero.")
        return

    print(f"📊 Muestras disponibles: {len(X)}")
    print(f"🎯 Tasa de peligro histórica: {Y.mean()*100:.1f}% (Target > 1% error)")
    
        # 🧠 PROFUNDIDAD DINÁMICA (Modo Colibrí vs Modo Búho)
    avg_recent_error = 0.0
    try:
        import subprocess, json
        # MODO COLIBRÍ: Leer solo las últimas 20 líneas con 'tail' (RAM ~0 MB)
        result = subprocess.run(['tail', '-n', '20', 'gym/data/ultimate_nutrition.jsonl'], capture_output=True, text=True)
        lines = [line.strip() for line in result.stdout.split('\n') if line.strip()]
        if lines:
            recent = [json.loads(l) for l in lines]
            errors = [float(r.get("target_error", 0)) for r in recent]
            avg_recent_error = sum(errors) / len(errors) if errors else 0.0
    except Exception:
        pass

    # Decidir profundidad según el estado del sistema
    if avg_recent_error < 0.5:
        dynamic_loops = 1
        depth_mode = "COLIBRÍ (1 loop)"
    elif avg_recent_error > 1.0:
        dynamic_loops = 5
        depth_mode = "BÚHO (5 loops)"
    else:
        dynamic_loops = 3
        depth_mode = "ESTÁNDAR (3 loops)"
    
    print(f"🧠 Profundidad de razonamiento: {depth_mode} | Error promedio: {avg_recent_error:.2f}%")
    
    W1, b1, W2, b2, W_loop, m, s, accuracy = train_looped_mlp(X, Y, loops=dynamic_loops)
    
    model_data = {
        "version": "inkling_looped_v2_learnable",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "samples_trained": len(X),
        "train_accuracy": float(accuracy),
        "architecture": "Looped MLP (3 loops, learnable W_loop)",
        "features": ["temp", "vrTemp", "voltage", "cv_dominios", "maxwell_energia", "euler_coprimo", "riemann_dist", "segwit_ok", "taproot_ok", "merkle_score"],
        "W1": W1.tolist(), "b1": b1.tolist(),
        "W2": W2.tolist(), "b2": b2.tolist(),
        "W_loop": W_loop.tolist(), # Guardamos la matriz de razonamiento aprendida
        "scaler_mean": m.tolist(), "scaler_std": s.tolist()
    }
    
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(model_data, indent=2))
    print(f"✅ Experto Inkling guardado en: {OUT_FILE.name}")
    print(f"📈 Precisión de entrenamiento del Gemelo: {accuracy*100:.2f}%")
    # 🧠 FASE 2: Inkling genera recomendación de acción
    try:
        pred_error = avg_recent_error if 'avg_recent_error' in dir() else 0.78
        if pred_error > 1.0:
            rec_action, rec_conf = "BAJAR_FREQ_580", "ALTA"
        elif pred_error < 0.5:
            rec_action, rec_conf = "SUBIR_FREQ_600", "ALTA"
        else:
            rec_action, rec_conf = "MANTENER", "MEDIA"
        
        rec_data = {"timestamp": _dt.now(_tz.utc).isoformat(), "action": rec_action, "confidence": rec_conf, "predicted_error": pred_error}
        rec_path = Path("data/processed/inkling_recommendations.jsonl")
        rec_path.parent.mkdir(exist_ok=True)
        with open(rec_path, "a") as f:
            f.write(json.dumps(rec_data) + "\n")
        print(f"🎯 Inkling recomienda: {rec_action} (Confianza: {rec_conf})")
    except Exception as e:
        print(f"⚠️ Error en recomendación: {e}")


if __name__ == "__main__":
    main()
