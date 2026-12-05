#!/usr/bin/env python3
"""Meta-MoE V2: Los expertos ahora tienen visión temporal de 5 pasos."""
import json
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
OUT = BASE / "data/processed/shadow_learner_v6_moe_v2"
OUT.mkdir(parents=True, exist_ok=True)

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

def train_mlp(X, Y, epochs=300, lr=0.02):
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

def predict(X, model):
    W1, b1, W2, b2, m, s = model
    X_norm = (X - m) / s
    return 1 / (1 + np.exp(-np.clip(np.maximum(0, X_norm @ W1 + b1) @ W2 + b2, -500, 500))).flatten()

def main():
    print("=== Meta-MoE V2 (Expertos con Memoria) ===")
    samples = load_data()
    X_all, Y = build_sequences(samples)
    
    n = len(Y)
    a = int(n * 0.85)
    X_tr, Y_tr = X_all[:a], Y[:a]
    X_te, Y_te = X_all[a:], Y[a:]

    # El truco: reshape (N, 30) a (N, 5, 6) para que los expertos vean su ventana
    X_tr_3d = X_tr.reshape(-1, 5, 6)
    X_te_3d = X_te.reshape(-1, 5, 6)

    def get_expert_window(X_3d, indices):
        return X_3d[:, :, indices].reshape(X_3d.shape[0], -1)

    print("Entrenando Expertos con visión de 5 pasos...")
    m_therm = train_mlp(get_expert_window(X_tr_3d, [0, 1, 2]), Y_tr)
    m_elec  = train_mlp(get_expert_window(X_tr_3d, [3, 4]), Y_tr)
    m_sys   = train_mlp(get_expert_window(X_tr_3d, [5]), Y_tr)
    
    print("Entrenando Experto V4...")
    m_v4 = train_mlp(X_tr, Y_tr)

    print("Entrenando Director...")
    def build_meta_features(X, X_3d):
        p_t = predict(get_expert_window(X_3d, [0,1,2]), m_therm)
        p_e = predict(get_expert_window(X_3d, [3,4]), m_elec)
        p_s = predict(get_expert_window(X_3d, [5]), m_sys)
        p_v4 = predict(X, m_v4)
        return np.column_stack((p_t, p_e, p_s, p_v4, X[:, -6:]))

    meta_X_tr = build_meta_features(X_tr, X_tr_3d)
    meta_X_te = build_meta_features(X_te, X_te_3d)
    meta_model = train_mlp(meta_X_tr, Y_tr, epochs=400)

    p_final = predict(meta_X_te, meta_model)

    def get_f1(y_true, probs):
        yp = (probs > 0.5).astype(int)
        tp = ((yp == 1) & (y_true == 1)).sum(); fp = ((yp == 1) & (y_true == 0)).sum()
        fn = ((yp == 0) & (y_true == 1)).sum()
        prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
        return 2 * prec * rec / max(prec + rec, 1e-10)

    f1_final = get_f1(Y_te, p_final)
    f1_v4 = get_f1(Y_te, predict(X_te, m_v4))

    print(f"\nF1 del V4 solo: {f1_v4:.4f}")
    print(f"F1 del Meta-MoE V2: {f1_final:.4f}")

    if f1_final > f1_v4 + 0.005:
        print("🎉 ¡El MoE V2 superó al V4! Guardando modelos...")
        # Aquí guardaríamos los 5 modelos para producción.
        model_data = {"architecture": "Meta-MoE-V2", "f1": f1_final}
        (OUT / "meta_moe_v2_report.json").write_text(json.dumps(model_data, indent=2))
    else:
        print("⚠️ El Meta-MoE V2 no superó al V4. El V4 sigue en el trono.")

if __name__ == "__main__":
    main()
