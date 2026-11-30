#!/usr/bin/env python3
"""
AI Bridge - Control de Frecuencia con IA
Versión limpia y funcional (sin errores de sintaxis).
"""
import json
import time
import urllib.request
import numpy as np
from pathlib import Path
from datetime import datetime

BASE = Path(__file__).resolve().parent.parent
BITAXE_IP = "192.168.18.45"
API = f"http://{BITAXE_IP}/api/system"
MODEL_PATH = BASE / "data/processed/stability_model.json"
AI_BRIDGE_LOG = BASE / "data/processed/ai_bridge_log.jsonl"

MIN_FREQ = 525
MAX_FREQ = 590
ERROR_LIMIT = 3.0
MLP_THRESHOLD = 0.85

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def get_info():
    try:
        with urllib.request.urlopen(f"{API}/info", timeout=15) as r:
            return json.loads(r.read())
    except Exception as e:
        log(f"Error API: {e}")
        return None

def set_freq(freq):
    payload = json.dumps({"frequency": freq}).encode()
    req = urllib.request.Request(API, data=payload, headers={"Content-Type": "application/json"}, method="PATCH")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except Exception as e:
        log(f"Error set_freq: {e}")
        return None

def predict_stability(data):
    if not MODEL_PATH.exists():
        return 0.0
    try:
        model = json.loads(MODEL_PATH.read_text())
        features = model["features"]
        X = [float(data.get(f, 0)) for f in features]
        X = X * 5  # Simular ventana de 5 pasos
        X = np.array(X)
        m = np.array(model["scaler_mean"])
        s = np.array(model["scaler_std"])
        X_norm = (X - m) / s
        W1 = np.array(model["W1"])
        b1 = np.array(model["b1"])
        W2 = np.array(model["W2"])
        b2 = np.array(model["b2"])
        Z1 = X_norm @ W1 + b1
        A1 = np.maximum(0, Z1)
        Z2 = A1 @ W2 + b2
        prob = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        return float(prob[0])
    except Exception:
        return 0.0

def main():
    log("AI Bridge iniciado con lógica corregida.")
    while True:
        info = get_info()
        if not info:
            time.sleep(60)
            continue
        
        freq = info.get("frequency", 575)
        temp = info.get("temp", 0)
        vr_temp = info.get("vrTemp", 0)
        err = info.get("errorPercentage", 0)
        fanrpm = info.get("fanrpm", 0)
        power = info.get("power", 0)
        
        current_data = {
            "temp": temp, "vrTemp": vr_temp, "fanrpm": fanrpm,
            "power": power, "frequency": freq, "errorPercentage": err
        }
        
        mlp_prob = predict_stability(current_data)
        
        target_freq = freq
        reason = "Estable"
        
        if err > ERROR_LIMIT or mlp_prob > MLP_THRESHOLD:
            if freq > MIN_FREQ:
                target_freq = max(freq - 25, MIN_FREQ)
                reason = f"Peligro (Err:{err:.2f}%, MLP:{mlp_prob:.2f}) -> Bajar a {target_freq}"
            else:
                reason = f"Peligro pero en mínimo ({MIN_FREQ})"
        elif temp < 58 and vr_temp < 72 and err < 0.3 and freq < MAX_FREQ:
            target_freq = min(freq + 5, MAX_FREQ)
            reason = f"Óptimo (Temp:{temp}°C) -> Subir a {target_freq}"
        
        # Guardar la decisión en el log para el reporte maestro
        try:
            import json
            from datetime import datetime, timezone
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "new_freq": target_freq if target_freq != freq else freq,
                "reason": reason
            }
            with AI_BRIDGE_LOG.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception:
            pass

        if target_freq != freq:
            log(f"{reason}. Aplicando {target_freq} MHz...")
            set_freq(target_freq)
        else:
            log(f"Freq:{freq} | Temp:{temp:.1f}°C | Err:{err:.2f}% | MLP:{mlp_prob*100:.1f}% | {reason}")
        
        time.sleep(300)

if __name__ == "__main__":
    main()
