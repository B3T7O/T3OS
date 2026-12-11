# --- T3OS: candado de instancia unica ---
import fcntl as _fcntl, sys as _sys
try:
    _lk = open('/tmp/t3os_mlp_evolver.lock', 'w')
    _fcntl.flock(_lk, _fcntl.LOCK_EX | _fcntl.LOCK_NB)
except (BlockingIOError, OSError):
    _sys.exit(0)
# --- fin candado ---

import subprocess
import sys
#!/usr/bin/env python3
"""
TEOS MLP Evolver
Reentrena el MLP V4 cada X horas con los datos más recientes.
Solo guarda el nuevo modelo si supera el F1-Score del modelo actual.
"""
import json
import time
import numpy as np
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data/raw/bitaxe_samples.marked.jsonl"
MODEL_PATH = BASE / "data/processed/stability_model.json"
REPORT_PATH = BASE / "data/processed/shadow_learner_v4/evolution_report.json"
LOG = BASE / "logs/mlp_evolver.log"

FEATURES = ["temp", "vrTemp", "fanrpm", "power", "frequency", "errorPercentage"]
WINDOW_SIZE = 5
LOOKAHEAD = 5
MIN_IMPROVEMENT = 0.01 # Mejora mínima del 1% para reemplazar el modelo

def log(msg):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"[{datetime.now().isoformat()}] {msg}\n")
    print(msg, flush=True)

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
            window.extend([float(samples[i+j].get(f, 0)) for f in FEATURES])
        future_errors = [float(samples[i+WINDOW_SIZE+k].get("errorPercentage", 0)) for k in range(LOOKAHEAD)]
        target = 1.0 if max(future_errors) > 1.0 else 0.0
        X.append(window)
        Y.append(target)
    return np.array(X), np.array(Y)

def train_mlp(X, Y, hidden=12, epochs=300, lr=0.01):
    n, d = X.shape
    np.random.seed(int(time.time())) # Semilla dinámica para evolucionar
    W1 = np.random.randn(d, hidden) * 0.1; b1 = np.zeros(hidden)
    W2 = np.random.randn(hidden, 1) * 0.1; b2 = np.zeros(1)
    for _ in range(epochs):
        Z1 = X @ W1 + b1; A1 = np.maximum(0, Z1); Z2 = A1 @ W2 + b2
        p = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        dZ2 = (p - Y.reshape(-1, 1)) / n
        dW2 = A1.T @ dZ2; db2 = dZ2.sum(axis=0)
        dA1 = dZ2 @ W2.T; dZ1 = dA1 * (Z1 > 0)
        dW1 = X.T @ dZ1; db1 = dZ1.sum(axis=0)
        W1 -= lr * dW1; b1 -= lr * db1; W2 -= lr * dW2; b2 -= lr * db2
    return W1, b1, W2, b2

def evaluate(y_true, probs):
    y_pred = (probs > 0.5).astype(int)
    tp = ((y_pred == 1) & (y_true == 1)).sum()
    fp = ((y_pred == 1) & (y_true == 0)).sum()
    fn = ((y_pred == 0) & (y_true == 1)).sum()
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    return 2 * prec * rec / max(prec + rec, 1e-10)

def main():


    # ==========================================
    # AUTOMATIZACIÓN TEOS v2 (Feynman Semanal + Riemann Cada 12h)
    # ==========================================
    print("\n🚀 [TEOS v2] Iniciando ciclo de evolución cognitiva...")
    
    # Verificar si es momento de ejecutar Feynman (cada 7 días)
    schedule_file = BASE / "data" / "processed" / "feynman_schedule.json"
    should_run_feynman = False
    
    try:
        if schedule_file.exists():
            with open(schedule_file, "r") as f:
                schedule = json.load(f)
            last_run = schedule.get("last_feynman_run", 0)
            days_since = (time.time() - last_run) / 86400  # Convertir a días
            
            if days_since >= 7:
                should_run_feynman = True
                print(f"   ℹ️ Han pasado {days_since:.1f} días. Ejecutando Feynman.")
            else:
                print(f"   ℹ️ Feynman se ejecutó hace {days_since:.1f} días. Próxima ejecución en {7 - days_since:.1f} días.")
        else:
            should_run_feynman = True
            print("   ℹ️ Primera ejecución de Feynman.")
    except Exception as e:
        print(f"   ⚠️ Error leyendo schedule: {e}. Ejecutando Feynman por seguridad.")
        should_run_feynman = True
    
    try:
        # 1. Redescubrir leyes físicas (Feynman) - SOLO SEMANALMENTE
        if should_run_feynman:
            print("   [1/2] 🧠 Actualizando leyes físicas (Feynman)...")
            result = subprocess.run(
                [sys.executable, str(BASE / "tools" / "feynman_symbolic_discovery.py")],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                print("   ✅ Leyes de Feynman actualizadas.")
                # Actualizar timestamp
                with open(schedule_file, "w") as f:
                    json.dump({"last_feynman_run": time.time()}, f)
            else:
                print(f"   ⚠️ Feynman falló: {result.stderr}")
        
        # 2. Analizar espectro actual (Riemann/Euler) - CADA 12 HORAS
        print("   [2/2] 🌀 Analizando espectro de estabilidad (Riemann)...")
        subprocess.run(
            [sys.executable, str(BASE / "tools" / "riemann_early_warning.py")],
            capture_output=True, text=True, timeout=30
        )
        print("✅ [TEOS v2] Ciclo cognitivo completado.\n")
    except Exception as e:
        print(f"⚠️ [TEOS v2] Error en ciclo cognitivo (se continúa con evolución normal): {e}\n")
    # ==========================================

    print("\n🚀 [TEOS v2] Iniciando ciclo de evolución cognitiva...")
    try:
        # 1. Redescubrir leyes físicas (Feynman)
        print("   [1/2] 🧠 Actualizando leyes físicas (Feynman)...")
        subprocess.run(
            [sys.executable, str(BASE / "tools" / "feynman_symbolic_discovery.py")],
            capture_output=True, text=True, timeout=60
        )
        
        # 2. Analizar espectro actual (Riemann/Euler)
        print("   [2/2] 🌀 Analizando espectro de estabilidad (Riemann)...")
        subprocess.run(
            [sys.executable, str(BASE / "tools" / "riemann_early_warning.py")],
            capture_output=True, text=True, timeout=30
        )
        print("✅ [TEOS v2] Ciclo cognitivo completado.\n")
    except Exception as e:
        print(f"⚠️ [TEOS v2] Error en ciclo cognitivo (se continúa con evolución normal): {e}\n")
    # ==========================================

    log("=== Iniciando evolución del MLP ===")
    samples = load_data()
    if len(samples) < 10000:
        log("Muy pocos datos para entrenar. Abortando.")
        return

    X, Y = build_sequences(samples)
    n = len(X)
    a = int(n*0.85)
    X_tr, Y_tr = X[:a], Y[:a]
    X_te, Y_te = X[a:], Y[a:]
    
    m, s = X_tr.mean(axis=0), X_tr.std(axis=0)
    s[s < 1e-8] = 1.0
    X_tr_s = (X_tr - m) / s
    X_te_s = (X_te - m) / s

    W1, b1, W2, b2 = train_mlp(X_tr_s, Y_tr)
    prob_te = 1 / (1 + np.exp(-np.clip(np.maximum(0, X_te_s @ W1 + b1) @ W2 + b2, -500, 500)))
    f1_new = evaluate(Y_te, prob_te)

    # --- T3OS FIX: comparacion justa (ambos modelos sobre los MISMOS datos recientes) ---
    f1_old_fair = 0.0
    if MODEL_PATH.exists():
        try:
            old_model = json.loads(MODEL_PATH.read_text())
            _om = np.array(old_model["scaler_mean"])
            _osd = np.array(old_model["scaler_std"]); _osd[_osd < 1e-8] = 1.0
            X_te_old = (X_te - _om) / _osd
            _W1, _b1 = np.array(old_model["W1"]), np.array(old_model["b1"])
            _W2, _b2 = np.array(old_model["W2"]), np.array(old_model["b2"])
            _prob = 1 / (1 + np.exp(-np.clip(np.maximum(0, X_te_old @ _W1 + _b1) @ _W2 + _b2, -500, 500)))
            f1_old_fair = evaluate(Y_te, _prob)
        except Exception as _e:
            log(f"Modelo anterior no evaluable en datos nuevos ({_e}); se asume 0.0")
            f1_old_fair = 0.0

    # Margen adaptativo con paciencia: 3 rechazos seguidos => margen 0
    PATIENCE_FILE = BASE / "data" / "processed" / "evolver_patience.txt"
    try:
        rejects = int(PATIENCE_FILE.read_text().strip())
    except Exception:
        rejects = 0
    margin = 0.0 if rejects >= 3 else 0.002

    log(f"F1 Nuevo: {f1_new:.3f} | F1 Actual (mismos datos): {f1_old_fair:.3f} | margen: {margin:.3f} | rechazos: {rejects}")

    accepted = f1_new > (f1_old_fair + margin) or not MODEL_PATH.exists()
    try:
        PATIENCE_FILE.write_text("0" if accepted else str(rejects + 1))
    except Exception:
        pass

    if accepted:
        log("🎉 ¡Evolución exitosa! Guardando nuevo modelo...")
        model = {
            "W1": W1.tolist(), "b1": b1.tolist(), "W2": W2.tolist(), "b2": b2.tolist(),
            "scaler_mean": m.tolist(), "scaler_std": s.tolist(),
            "features": FEATURES, "window_size": WINDOW_SIZE
        }
        MODEL_PATH.write_text(json.dumps(model, indent=2))
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metrics": {"f1": f1_new}, "improvement": f1_new - f1_old_fair
        }, indent=2))
    else:
        log("El modelo nuevo no superó al anterior. Manteniendo versión actual.")

if __name__ == "__main__":
    # Bucle de evolución (cada 12 horas)
    while True:
        try:
            main()
        except Exception as e:
            log(f"ERROR: {e}")
        log("Durmiendo 12 horas hasta la próxima evolución...")
        time.sleep(43200) # 12 horas en segundos
