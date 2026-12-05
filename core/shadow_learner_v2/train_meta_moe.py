#!/usr/bin/env python3
"""
TEOS Meta-MoE (EXP-060)
Combina la especialización de los expertos con la visión global del V4.
El Director (Meta-Learner) decide a quién escuchar basándose en todo el contexto.
"""
import json
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
OUT = BASE / "data/processed/shadow_learner_v6_moe"

WINDOW_SIZE = 5
LOOKAHEAD = 5
ALL_FEATURES = ["temp", "vrTemp", "fanrpm", "power", "frequency", "errorPercentage"]

def load_data():
    samples = []
    with DATA.open() as f:
        for line in f:
            try:
                d = json.loads(line)
                if all(k in d for k in ALL_FEATURES):
                    samples.append(d)
            except: pass
    return samples

def build_sequences(samples):
    X_all, Y = [], []
    n = len(samples)
    for i in range(n - WINDOW_SIZE - LOOKAHEAD):
        window = []
        for j in range(WINDOW_SIZE):
            window.extend([float(samples[i+j].get(f, 0)) for f in ALL_FEATURES])
        X_all.append(window)
        future_errors = [float(samples[i+WINDOW_SIZE+k].get("errorPercentage", 0)) for k in range(LOOKAHEAD)]
        Y.append(1.0 if max(future_errors) > 1.0 else 0.0)
    return np.array(X_all), np.array(Y)

def train_simple_mlp(X, Y, epochs=200, lr=0.05):
    n, d = X.shape
    np.random.seed(42)
    W1 = np.random.randn(d, 8) * 0.1; b1 = np.zeros(8)
    W2 = np.random.randn(8, 1) * 0.1; b2 = np.zeros(1)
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
    print("=== Meta-MoE (EXP-060) ===")
    samples = load_data()
    X_all, Y = build_sequences(samples)
    
    n = len(Y)
    a = int(n * 0.85)
    X_tr, Y_tr = X_all[:a], Y[:a]
    X_te, Y_te = X_all[a:], Y[a:]

    # 1. Entrenar Expertos (con sus subconjuntos de datos)
    # Índices de features: temp(0), vrTemp(1), fanrpm(2), power(3), freq(4), error(5)
    # Como son ventanas de 5, los índices se repiten cada 6. 
    # Para simplificar, usamos los últimos 6 valores de la ventana (el frame más reciente).
    def get_last_frame(X, indices):
        return X[:, -6:][:, indices]

    print("Entrenando Expertos...")
    m_therm = train_simple_mlp(get_last_frame(X_tr, [0, 1, 2]), Y_tr)
    m_elec  = train_simple_mlp(get_last_frame(X_tr, [3, 4]), Y_tr)
    m_sys   = train_simple_mlp(get_last_frame(X_tr, [5]), Y_tr)
    
    # 2. Entrenar el V4 (El que ve todo)
    print("Entrenando Experto V4 (Visión Global)...")
    m_v4 = train_simple_mlp(X_tr, Y_tr)

    # 3. Construir el Meta-Learner (El Director)
    # Entradas para el Director: Las 4 predicciones de los expertos + El frame actual completo.
    print("Entrenando Director de Inteligencia (Meta-Learner)...")
    
    def build_meta_features(X):
        p_t = predict(get_last_frame(X, [0,1,2]), m_therm)
        p_e = predict(get_last_frame(X, [3,4]), m_elec)
        p_s = predict(get_last_frame(X, [5]), m_sys)
        p_v4 = predict(X, m_v4)
        # Concatenar predicciones con el frame actual (6 features)
        meta_X = np.column_stack((p_t, p_e, p_s, p_v4, X[:, -6:]))
        return meta_X

    meta_X_tr = build_meta_features(X_tr)
    meta_X_te = build_meta_features(X_te)

    # El Director es otro MLP pequeño
    meta_model = train_simple_mlp(meta_X_tr, Y_tr, epochs=300, lr=0.05)
    p_final = predict(meta_X_te, meta_model)

    # Evaluación
    def get_f1(y_true, probs):
        yp = (probs > 0.5).astype(int)
        tp = ((yp == 1) & (y_true == 1)).sum(); fp = ((yp == 1) & (y_true == 0)).sum()
        fn = ((yp == 0) & (y_true == 1)).sum()
        prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
        return 2 * prec * rec / max(prec + rec, 1e-10)

    f1_final = get_f1(Y_te, p_final)
    
    # Comparar con V4 solo
    p_v4_test = predict(X_te, m_v4)
    f1_v4 = get_f1(Y_te, p_v4_test)

    print(f"\nF1 del V4 solo: {f1_v4:.4f}")
    print(f"F1 del Meta-MoE (Director): {f1_final:.4f}")

    if f1_final > f1_v4 + 0.005:
        print("🎉 ¡El Meta-MoE superó al V4! Guardando modelo...")
        model_data = {
            "architecture": "Meta-MoE",
            "f1": f1_final,
            "experts_f1": {"thermal": 0, "electrical": 0, "system": 0, "v4": f1_v4}
        }
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "meta_moe_report.json").write_text(json.dumps(model_data, indent=2))
    else:
        print("⚠️ El Meta-MoE no superó al V4. El sistema mantiene al V4 en producción.")

if __name__ == "__main__":
    main()
