#!/usr/bin/env python3
"""
TEOS Shadow Learner V3 - dual model training.
  Option 1: binary classifier (error > 1% in next N samples?)
  Option 2: residual MLP predicting delta hashrate (not absolute)
Pure numpy. No sklearn. Temporal split. Rejects if not > MIN_IMPROVEMENT.
"""
import json
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parents[2]
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
OUT = BASE / "data/processed/shadow_learner_v3"
OUT.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "hashRate", "hashRate_1m", "hashRate_10m", "hashRate_1h",
    "temp", "vrTemp", "power", "voltage", "frequency", "fanrpm",
    "errorPercentage", "wifiRSSI",
]
LOOKAHEAD = 5
MIN_IMPROVEMENT = 0.05
TRAIN_RATIO, VAL_RATIO = 0.70, 0.15


def load():
    samples = []
    with DATA.open() as f:
        for line in f:
            try:
                d = json.loads(line)
                if all(k in d for k in FEATURES[:5]):
                    samples.append(d)
            except Exception:
                pass
    return samples


def build(samples):
    X, y_err, y_delta = [], [], []
    n = len(samples)
    for i, s in enumerate(samples):
        row = [float(s.get(f) or 0) for f in FEATURES]
        fut = 0
        for j in range(i + 1, min(i + 1 + LOOKAHEAD, n)):
            if (samples[j].get("errorPercentage") or 0) > 1.0:
                fut = 1
                break
        if i + 1 < n:
            delta = float(samples[i + 1].get("hashRate") or 0) - float(s.get("hashRate") or 0)
        else:
            delta = 0.0
        X.append(row); y_err.append(fut); y_delta.append(delta)
    return np.array(X, dtype=float), np.array(y_err), np.array(y_delta)


def split(n):
    a = int(n * TRAIN_RATIO)
    b = int(n * (TRAIN_RATIO + VAL_RATIO))
    return np.arange(0, a), np.arange(a, b), np.arange(b, n)


def standardize(X_tr, X_va, X_te):
    m = X_tr.mean(axis=0); s = X_tr.std(axis=0)
    s[s < 1e-8] = 1.0
    return (X_tr - m) / s, (X_va - m) / s, (X_te - m) / s, m, s


def train_logreg(X, y, epochs=500, lr=0.1):
    n, d = X.shape
    w = np.zeros(d); b = 0.0
    pos = max(y.sum(), 1); neg = max(len(y) - pos, 1)
    weights = np.where(y == 1, len(y) / (2 * pos), len(y) / (2 * neg))
    for _ in range(epochs):
        z = X @ w + b
        p = 1 / (1 + np.exp(-np.clip(z, -500, 500)))
        dz = weights * (p - y) / n
        w -= lr * (X.T @ dz)
        b -= lr * dz.sum()
    return w, b


def eval_logreg(X, y, w, b):
    p = 1 / (1 + np.exp(-np.clip(X @ w + b, -500, 500)))
    yp = (p > 0.5).astype(int)
    acc = (yp == y).mean()
    tp = ((yp == 1) & (y == 1)).sum(); fp = ((yp == 1) & (y == 0)).sum()
    fn = ((yp == 0) & (y == 1)).sum()
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-10)
    return float(acc), float(prec), float(rec), float(f1)


def train_mlp(X, y, hidden=8, epochs=300, lr=0.01):
    n, d = X.shape
    np.random.seed(42)
    W1 = np.random.randn(d, hidden) * 0.1; b1 = np.zeros(hidden)
    W2 = np.random.randn(hidden, 1) * 0.1; b2 = np.zeros(1)
    for _ in range(epochs):
        Z1 = X @ W1 + b1; A1 = np.maximum(0, Z1); Z2 = A1 @ W2 + b2
        dZ2 = 2 * (Z2.flatten() - y) / n
        dW2 = A1.T @ dZ2.reshape(-1, 1); db2 = dZ2.sum()
        dA1 = dZ2.reshape(-1, 1) @ W2.T; dZ1 = dA1 * (Z1 > 0)
        W1 -= lr * (X.T @ dZ1); b1 -= lr * dZ1.sum(axis=0)
        W2 -= lr * dW2; b2 -= lr * db2
    return W1, b1, W2, b2


def predict_mlp(X, W1, b1, W2, b2):
    return (np.maximum(0, X @ W1 + b1) @ W2 + b2).flatten()


def main():
    print("=== TEOS Shadow Learner V3 ===")
    samples = load()
    print(f"Samples: {len(samples)}")
    if len(samples) < 1000:
        print("Too few samples"); return
    X, y_err, y_delta = build(samples)
    print(f"X: {X.shape} | error rate: {y_err.mean()*100:.1f}% | delta mean: {y_delta.mean():.3f} std: {y_delta.std():.3f}")
    tr, va, te = split(len(X))
    X_tr, X_va, X_te, m, s = standardize(X[tr], X[va], X[te])

    # ==== OPTION 1 ====
    print(f"\n=== OPTION 1: classifier (error next {LOOKAHEAD} samples?) ===")
    w, b = train_logreg(X_tr, y_err[tr])
    acc_va, p_va, r_va, f1_va = eval_logreg(X_va, y_err[va], w, b)
    acc_te, p_te, r_te, f1_te = eval_logreg(X_te, y_err[te], w, b)
    base_acc = 1 - y_err[te].mean()
    print(f"Baseline acc: {base_acc:.4f}")
    print(f"Val : acc={acc_va:.4f} prec={p_va:.3f} rec={r_va:.3f} f1={f1_va:.3f}")
    print(f"Test: acc={acc_te:.4f} prec={p_te:.3f} rec={r_te:.3f} f1={f1_te:.3f}")
    opt1_status = "ACCEPTED" if f1_te > MIN_IMPROVEMENT else "REJECTED"
    print(f"Status: {opt1_status}")

    # ==== OPTION 2 ====
    print("\n=== OPTION 2: residual MLP (delta hashrate) ===")
    W1, b1, W2, b2 = train_mlp(X_tr, y_delta[tr])
    pred_va = predict_mlp(X_va, W1, b1, W2, b2)
    pred_te = predict_mlp(X_te, W1, b1, W2, b2)
    mae_va = float(np.mean(np.abs(pred_va - y_delta[va])))
    mae_te = float(np.mean(np.abs(pred_te - y_delta[te])))
    persist_va = float(np.mean(np.abs(y_delta[va])))
    persist_te = float(np.mean(np.abs(y_delta[te])))
    print(f"Persistence MAE: val={persist_va:.4f} test={persist_te:.4f}")
    print(f"MLP MAE:         val={mae_va:.4f} test={mae_te:.4f}")
    imp = (persist_te - mae_te) / max(persist_te, 1e-10)
    opt2_status = "ACCEPTED" if imp > MIN_IMPROVEMENT else "REJECTED"
    print(f"Improvement: {imp*100:.2f}% -> {opt2_status}")

    # ==== SAVE ====
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data_samples": len(samples), "lookahead": LOOKAHEAD,
        "option1": {
            "model": "logreg_v1", "status": opt1_status,
            "baseline_acc": base_acc,
            "val": {"acc": acc_va, "f1": f1_va, "prec": p_va, "rec": r_va},
            "test": {"acc": acc_te, "f1": f1_te, "prec": p_te, "rec": r_te},
            "weights": w.tolist(), "intercept": float(b),
        },
        "option2": {
            "model": "mlp_residual_v3", "status": opt2_status,
            "persist_mae_val": persist_va, "persist_mae_test": persist_te,
            "mlp_mae_val": mae_va, "mlp_mae_test": mae_te,
            "improvement": float(imp),
            "W1": W1.tolist(), "b1": b1.tolist(),
            "W2": W2.tolist(), "b2": b2.tolist(),
        },
        "scaler": {"mean": m.tolist(), "std": s.tolist()},
        "features": FEATURES,
    }
    (OUT / "training_report.json").write_text(json.dumps(report, indent=2))
    if opt1_status == "ACCEPTED":
        (OUT / "classifier_v1.json").write_text(json.dumps(report["option1"], indent=2))
        print("✓ classifier_v1.json saved")
    if opt2_status == "ACCEPTED":
        (OUT / "residual_mlp_v3.json").write_text(json.dumps(report["option2"], indent=2))
        print("✓ residual_mlp_v3.json saved")
    print(f"\nReport: {OUT / 'training_report.json'}")


if __name__ == "__main__":
    main()
