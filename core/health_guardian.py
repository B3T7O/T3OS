import json
import urllib.request
import numpy as np
from pathlib import Path
from datetime import datetime

MODEL_PATH = Path(__file__).parent.parent / "data/processed/shadow_model_v2.json"
LOG_PATH = Path(__file__).parent.parent / "data/processed/bitaxe_health_log.jsonl"
BITAXE_IP = "192.168.18.45"

def check_health():
    try:
        # 1. Cargar el cerebro del Gemelo V2
        with open(MODEL_PATH, 'r') as f:
            model = json.load(f)
        W1, b1 = np.array(model['W1']), np.array(model['b1'])
        W2, b2 = np.array(model['W2']), np.array(model['b2'])
        m, s = np.array(model['scaler_mean']), np.array(model['scaler_std'])
        window_size = model.get('window_size', 5)

        # 2. Obtener datos en vivo (Timeout corto para no bloquear el scheduler)
        try:
            with urllib.request.urlopen(f'http://{BITAXE_IP}/api/system/info', timeout=3) as r:
                live_data = json.loads(r.read())
        except Exception:
            print("[HEALTH GUARDIAN] Bitaxe no responde. Omitiendo chequeo.")
            return

        # 3. Extraer características físicas
        temp = float(live_data.get('temp', 0))
        voltage = float(live_data.get('coreVoltageActual', live_data.get('voltage', 0)))
        error = float(live_data.get('errorPercentage', 0))
        power = float(live_data.get('power', 0))
        hashrate = float(live_data.get('hashRate', 0))
        
        domains = live_data.get('hashrateMonitor', {}).get('asics', [{}])[0].get('domains', [0, 0, 0, 0])
        if len(domains) == 4 and sum(domains) > 0:
            cv = (np.std(domains) / np.mean(domains)) * 100
        else:
            cv = 0.0
        
        avalanche = 50.0  # Valor neutro para instantáneas únicas
        is_desbalance = 1.0 if cv > 8.0 else 0.0
        
        features = [temp, voltage, error, cv, avalanche, is_desbalance]
        
        # 4. Forward Pass del Gemelo (Simulando ventana con el estado actual)
        X = np.array(features * window_size)
        X_norm = (X - m) / s
        Z1 = X_norm @ W1 + b1
        A1 = np.maximum(0, Z1)
        Z2 = A1 @ W2 + b2
        
        prob_matrix = 1 / (1 + np.exp(-np.clip(Z2, -500, 500)))
        prob = float(prob_matrix.item())

        # 5. Determinar estado
        if prob < 0.15: status = "OPTIMAL"
        elif prob < 0.40: status = "WARNING"
        else: status = "CRITICAL"

        # 6. Guardar en el historial de salud
        log_entry = {
            "timestamp": datetime.now().astimezone().isoformat(),
            "temp": temp,
            "voltage": voltage,
            "error_pct": round(error, 3),
            "power_w": round(power, 2),
            "hashrate_ghs": round(hashrate, 2),
            "j_per_th": round(power * 1000 / hashrate, 2) if hashrate > 0 else None,
            "cv_pct": round(cv, 2),
            "instability_prob": round(prob, 4),
            "status": status
        }
        
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(json.dumps(log_entry) + '\n')
        
        print(f"[HEALTH GUARDIAN] Estado: {status} | Prob. Inestabilidad: {prob:.1%} | CV Dominios: {cv:.1f}%")

    except Exception as e:
        print(f"[HEALTH GUARDIAN] Error durante el chequeo: {e}")

if __name__ == "__main__":
    check_health()
