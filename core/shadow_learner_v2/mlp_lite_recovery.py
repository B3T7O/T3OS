#!/usr/bin/env python3
# TEOS Neurona Nexus - MLP Lite Recovery V2
# Aprendizaje residual con Adam y validacion temporal.

import json
import hashlib
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
OLD = BASE / "data/processed/model_weights.json"
OUT = BASE / "data/processed/shadow_learner_v2"

FEATURES = [
    "hashRate_10m", "hashRate_1m", "hashRate_1h",
    "temp", "vrTemp", "errorPercentage",
    "frequency", "power", "wifiRSSI"
]

HIDDEN = 12
LR = 0.001
EPOCHS = 150
BATCH = 256
PATIENCE = 15
SEED = 42


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_data():
    records = []

    with DATA.open() as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("quality") != "ok":
                    continue

                t = datetime.fromisoformat(r["timestamp"]).timestamp()
                x = [float(r[k]) for k in FEATURES]
                y = float(r["hashRate_10m"])

                if np.isfinite(x).all() and np.isfinite(y):
                    records.append((t, x, y))
            except (ValueError, TypeError, KeyError):
                continue

    records.sort(key=lambda z: z[0])
    return records


def build_pairs(records):
    X, Y, P = [], [], []

    for a, b in zip(records[:-1], records[1:]):
        dt = b[0] - a[0]

        if 0 < dt <= 180:
            X.append(a[1])
            Y.append(b[2] - a[2])
            P.append(a[2])

    return (
        np.asarray(X, dtype=float),
        np.asarray(Y, dtype=float).reshape(-1, 1),
        np.asarray(P, dtype=float).reshape(-1, 1)
    )


def forward(X, W1, b1, W2, b2):
    z = X @ W1 + b1
    a = np.maximum(0, z)
    y = a @ W2 + b2
    return z, a, y


def train(X, Y, seed=SEED):
    rng = np.random.default_rng(seed)

    n, features = X.shape

    W1 = rng.normal(0, np.sqrt(2/features), (features, HIDDEN))
    b1 = np.zeros((1, HIDDEN))
    W2 = rng.normal(0, 0.01, (HIDDEN, 1))
    b2 = np.zeros((1, 1))

    params = [W1, b1, W2, b2]
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]

    best = None
    best_loss = float("inf")
    patience = 0
    step = 0

    for epoch in range(EPOCHS):
        indices = rng.permutation(len(X))

        for start in range(0, len(X), BATCH):
            idx = indices[start:start+BATCH]
            xb, yb = X[idx], Y[idx]

            z, a, pred = forward(xb, W1, b1, W2, b2)
            err = pred - yb
            count = len(xb)

            dw2 = a.T @ err / count
            db2 = np.mean(err, axis=0, keepdims=True)

            da = err @ W2.T
            dz = da * (z > 0)

            dw1 = xb.T @ dz / count
            db1 = np.mean(dz, axis=0, keepdims=True)

            grads = [dw1, db1, dw2, db2]
            step += 1

            for i, (p, g) in enumerate(zip(params, grads)):
                m[i] = 0.9*m[i] + 0.1*g
                v[i] = 0.999*v[i] + 0.001*(g*g)

                mh = m[i] / (1 - 0.9**step)
                vh = v[i] / (1 - 0.999**step)

                p -= LR * mh / (np.sqrt(vh) + 1e-8)

        _, _, val_pred = forward(X_VAL, W1, b1, W2, b2)
        val_loss = float(np.mean((val_pred - Y_VAL)**2))

        if val_loss < best_loss - 1e-7:
            best_loss = val_loss
            best = [p.copy() for p in params]
            patience = 0
        else:
            patience += 1

        if epoch % 10 == 0:
            print(f"Epoch {epoch}: val_MSE={val_loss:.6f}")

        if patience >= PATIENCE:
            print("Early stopping:", epoch)
            break

    return best


def main():
    global X_VAL, Y_VAL

    OUT.mkdir(parents=True, exist_ok=True)
    original_hash = sha(OLD)

    print("========== MLP LITE RESIDUAL V2 ==========")

    records = load_data()
    X, delta, persistence = build_pairs(records)

    cut = int(len(X) * 0.80)

    X_train_full = X[:cut]
    D_train_full = delta[:cut]

    X_test = X[cut:]
    D_test = delta[cut:]
    P_test = persistence[cut:]

    # Validacion interna, separada cronologicamente.
    inner = int(len(X_train_full) * 0.90)

    X_fit = X_train_full[:inner]
    D_fit = D_train_full[:inner]

    X_VAL_RAW = X_train_full[inner:]
    Y_VAL_RAW = D_train_full[inner:]

    mean_x = X_fit.mean(axis=0)
    std_x = X_fit.std(axis=0)
    std_x[std_x < 1e-8] = 1.0

    mean_d = float(D_fit.mean())
    std_d = float(D_fit.std())

    if std_d < 1e-8:
        raise RuntimeError("Variacion residual insuficiente")

    X_fit = (X_fit - mean_x) / std_x
    X_VAL = (X_VAL_RAW - mean_x) / std_x
    Y_VAL = (Y_VAL_RAW - mean_d) / std_d

    D_fit = (D_fit - mean_d) / std_d

    print("Muestras:", len(X))
    print("Entrenamiento:", len(X_fit))
    print("Validacion interna:", len(X_VAL))
    print("Test independiente:", len(X_test))
    print("Desviacion residual:", std_d)

    W1, b1, W2, b2 = train(X_fit, D_fit)

    # Test final: nunca utilizado para entrenar.
    Xn = (X_test - mean_x) / std_x
    _, _, pred_norm = forward(Xn, W1, b1, W2, b2)

    predicted_delta = pred_norm * std_d + mean_d
    predictions = P_test + predicted_delta

    actual = P_test + D_test

    mae_mlp = float(np.mean(np.abs(actual - predictions)))
    mae_base = float(np.mean(np.abs(actual - P_test)))

    rmse_mlp = float(np.sqrt(np.mean((actual-predictions)**2)))
    rmse_base = float(np.sqrt(np.mean((actual-P_test)**2)))

    improvement = (
        (mae_base-mae_mlp)/mae_base*100
        if mae_base > 0 else 0
    )

    print("\n========== RESULTADOS TEST ==========")
    print(f"MLP MAE:          {mae_mlp:.5f} GH/s")
    print(f"Persistencia MAE: {mae_base:.5f} GH/s")
    print(f"MLP RMSE:         {rmse_mlp:.5f} GH/s")
    print(f"Persistencia RMSE:{rmse_base:.5f} GH/s")
    print(f"Mejora:           {improvement:.2f}%")

    model = {
        "version": 2,
        "type": "residual_mlp",
        "features": FEATURES,
        "W1": W1.tolist(),
        "b1": b1.tolist(),
        "W2": W2.tolist(),
        "b2": b2.tolist(),
        "X_mean": mean_x.tolist(),
        "X_std": std_x.tolist(),
        "delta_mean": mean_d,
        "delta_std": std_d
    }

    report = {
        "model": "mlp_lite_residual_v2",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "training_samples": len(X_fit),
        "validation_samples": len(X_VAL),
        "test_samples": len(X_test),
        "mae_mlp": mae_mlp,
        "mae_persistence": mae_base,
        "rmse_mlp": rmse_mlp,
        "rmse_persistence": rmse_base,
        "improvement_percent": improvement,
        "original_weights_sha256": original_hash,
        "original_weights_preserved": sha(OLD) == original_hash,
        "status": "CANDIDATE" if improvement > 0 else "REJECTED"
    }

    (OUT / "mlp_lite_recovery_weights.json").write_text(
        json.dumps(model, indent=2)
    )

    (OUT / "mlp_lite_recovery_report.json").write_text(
        json.dumps(report, indent=2)
    )

    print("\nESTADO:", report["status"])
    print("Pesos originales intactos:",
          report["original_weights_preserved"])


if __name__ == "__main__":
    main()
