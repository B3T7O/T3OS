#!/bin/bash
echo "🏋️‍♂️ SISTEMA NERVIOSO T3OS 24/7: Gemelo + Evolver + Shadow + Network + Crypto"
while true; do
    # 1. Network Context: Predice congestión y riesgo de la red
    python3 tools/network_context.py >> gym/data/gym_network.log 2>&1
    
    # 2. Crypto Audit: Valida SegWit/Taproot reales
    python3 tools/crypto_audit_taproot.py >> gym/data/gym_crypto.log 2>&1
    
    # 3. El gemelo come (fusiona TODO: física, mates, cripto, red)
    python3 gym/data_fusion.py >> gym/data/gym_feed.log 2>&1
    
    # 4. El gemelo entrena con los datos acumulados
    python3 gym/train_inkling.py >> gym/data/gym_train.log 2>&1
    
    # 5. El evolver intenta mejorar el modelo MLP base
    python3 tools/mlp_evolver.py >> gym/data/gym_evolve.log 2>&1
    
    # 6. Shadow Evaluator se recalibra con datos frescos
    python3 -c "
import json, numpy as np
from pathlib import Path
try:
    data_file = Path('gym/data/ultimate_nutrition.jsonl')
    model_file = Path('data/processed/stability_model.json')
    if not data_file.exists() or data_file.stat().st_size == 0: exit(0)
    X, Y = [], []
    with data_file.open('r') as f:
        for line in f:
            d = json.loads(line)
            fis = d.get('fisica', {})
            features = [float(fis.get('temp', 0)), float(fis.get('vrTemp', 0)), float(fis.get('voltage', 0))/1000, float(fis.get('power', 0)), float(fis.get('frequency', 0)), float(d.get('target_error', 0))]
            X.append(features)
            Y.append(1.0 if d.get('target_error', 0) > 1.0 else 0.0)
    if len(X) < 10: exit(0)
    X, Y = np.array(X), np.array(Y)
    m, s = X.mean(axis=0), X.std(axis=0); s[s < 1e-8] = 1.0
    X_norm = (X - m) / s
    np.random.seed(42)
    W1, b1 = np.random.randn(6, 8) * 0.1, np.zeros(8)
    W2, b2 = np.random.randn(8, 1) * 0.1, np.zeros(1)
    for _ in range(300):
        Z1 = X_norm @ W1 + b1; A1 = np.maximum(0, Z1)
        Z2 = A1 @ W2 + b2; p = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        dZ2 = (p - Y.reshape(-1, 1)) / len(X)
        W1 -= 0.01 * (X_norm.T @ (dZ2 @ W2.T * (Z1 > 0))); b1 -= 0.01 * (dZ2 @ W2.T * (Z1 > 0)).sum(axis=0)
        W2 -= 0.01 * (A1.T @ dZ2); b2 -= 0.01 * dZ2.sum(axis=0)
    model = {'W1': W1.tolist(), 'b1': b1.tolist(), 'W2': W2.tolist(), 'b2': b2.tolist(), 'scaler_mean': m.tolist(), 'scaler_std': s.tolist(), 'features': ['temp', 'vrTemp', 'fanrpm', 'power', 'frequency', 'errorPercentage'], 'window_size': 1, 'calibrated_on': 'now', 'target_prob': 0.5}
    model_file.parent.mkdir(parents=True, exist_ok=True)
    model_file.write_text(json.dumps(model, indent=2))
except Exception: pass
" >> gym/data/gym_shadow_retrain.log 2>&1

    # 7. Registro de progreso
    echo "[$(date '+%H:%M:%S')] Ciclo completo. Muestras: $(wc -l < gym/data/ultimate_nutrition.jsonl)" >> gym/data/gym_progress.log
    
    sleep 300
done
