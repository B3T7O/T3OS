#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
import os, time, sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.resonance_engine import resonance_engine


from tools.teos_v2_integration import get_inkling2_decision

# ==============================================================================
# === EXP-088: Integración de Riesgo Cuántico y Análisis Frecuencial (PQ-FFT) ===
# ==============================================================================
ENABLE_PQ_FFT_MONITORING = True  # Bandera para activar/desactivar esta función
PQ_FFT_THRESHOLD = 2.5  # ratio mag_pico/promedio; calibrar con tools/calibrate_pq_fft.py
PQ_FFT_MODE = os.environ.get("PQ_FFT_MODE", "shadow")  # shadow | enforce

try:
    from gym.quantum_chip_sim import compute_quantum_risk_score
    _HAS_QUANTUM_SIM = True
except ImportError:
    _HAS_QUANTUM_SIM = False

# Importación segura del puente ML-KEM
try:
    sys.path.insert(0, str(ROOT / "pq_integration"))
    from ml_kem_bridge import MLKEMBridge
    _HAS_PQ_FFT = True
except ImportError:
    _HAS_PQ_FFT = False
# ==============================================================================

PRED_PATH = ROOT / "data/processed/learning_predictions_v2.jsonl"
LOG_PATH = ROOT / "data/processed/ai_bridge_log.jsonl"
BITAXE_URL = "http://192.168.18.45/api/system/info"

# Límites de Seguridad (El Cinturón)
MIN_FREQ = 575
MAX_FREQ = 600
MAX_CHANGE = 5  # ±5 MHz por ciclo
MIN_CONFIDENCE = 3.0  # % mínimo de diferencia (predicción vs hashrate 10m) para actuar
MAX_PRED_AGE_S = 900  # el campeón debe tener < 15 min; si no, no se actúa

def get_evolve_prediction():
    evolve_path = ROOT / "data" / "processed" / "evolve_live_prediction.json"
    if not evolve_path.exists(): return None
    try:
        with evolve_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            ts = data.get("timestamp")
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(ts)).total_seconds()
            if not 0 <= age <= MAX_PRED_AGE_S:
                print(f"⚠️ Campeón fuera de ventana temporal ({age/60:.0f} min); no se usa.")
                return None
            return data.get("combined_prediction_GHs")
    except Exception:
        return None

def get_latest_prediction():
    if not PRED_PATH.exists(): return None
    with PRED_PATH.open("r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
        for line in reversed(lines):
            try:
                p = json.loads(line)
                if p.get("method") == "mlp_lite":
                    return p.get("predicted_hashRate_GHs")
            except: continue
    return None

def get_current_state():
    with urllib.request.urlopen(BITAXE_URL, timeout=5) as r:
        return json.loads(r.read())

def apply_change(new_freq, reason):
    payload = json.dumps({"frequency": new_freq}).encode()
    req = urllib.request.Request(
        "http://192.168.18.45/api/system",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="PATCH"
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        if r.status == 200:
            print(f"✅ IA aplicó cambio: {new_freq} MHz ({reason})")
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "new_freq": new_freq, "reason": reason}) + "\n")

def get_last_change_time():
    # Lee el timestamp del ÚLTIMO CAMBIO REAL de frecuencia.
    # NO lee bridge_decisions.jsonl (eso se escribe cada run, no cada cambio).
    CHANGE_FILE = ROOT / "data" / "processed" / "last_freq_change.txt"
    if not CHANGE_FILE.exists(): return None
    try:
        ts = float(CHANGE_FILE.read_text().strip())
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    except:
        return None

def apply_quantum_defense(dynamic_max_change, dynamic_min_confidence, q_risk, threshold=0.4):
    """EXP-088 v2 (Nash): ante riesgo cuántico alto, priorizar estabilidad."""
    if q_risk > threshold:
        return max(2, dynamic_max_change - 1), min(5.0, dynamic_min_confidence + 1.0), True
    return dynamic_max_change, dynamic_min_confidence, False

# ==============================================================================
# NUEVA FUNCIÓN: Análisis Frecuencial en Tiempo Real con Sello ML-KEM
# ==============================================================================
# ==============================================================================
# [PRODUCCIÓN-PQ] Sellado ML-DSA-65 (FIPS 204) sobre backend tiempo-constante
# (pyca/cryptography >= 45). Modo shadow: telemetría firmada, no bloquea.
# Modo enforce (PQ_FFT_MODE): solo veredictos con firma verificada activan la
# defensa Nash — fail-closed. Umbral: PQ_FFT_THRESHOLD, calibrar con
# tools/calibrate_pq_fft.py. Ejecución: systemd como usuario con .venv (run_bridge.sh).
# ==============================================================================
def check_pq_fft_health():
    """Analiza las últimas 2000 líneas de shares para detectar patrones zombis."""
    if not ENABLE_PQ_FFT_MONITORING:  # el sello ML-DSA ya no depende del puente Rust
        return False, None  # No hay amenaza si está desactivado o no disponible

    import numpy as np
    from scipy.fft import fft, fftfreq
    
    shares_path = ROOT / "data" / "raw" / "bitaxe_samples.marked.jsonl"
    if not shares_path.exists():
        return False

    try:
        # Leer solo las últimas 2000 líneas para eficiencia en tiempo real
        with open(shares_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        recent_lines = lines[-2000:] if len(lines) > 2000 else lines
        
        timestamps = []
        for line in recent_lines:
            try:
                data = json.loads(line)
                ts_raw = data.get('timestamp') or data.get('time') or data.get('ts')
                if ts_raw:
                    if isinstance(ts_raw, str):
                        ts_float = datetime.fromisoformat(ts_raw.replace('Z', '+00:00')).timestamp()
                    else:
                        ts_float = float(ts_raw)
                    timestamps.append(ts_float)
            except:
                continue

        if len(timestamps) < 100:
            return False, None  # Insuficientes datos

        # CORRECCIÓN: Línea completa y válida
        timestamps = np.sort(np.array(timestamps))
        bin_size = 5.0  # Ventanas de 5 segundos
        min_ts = timestamps[0]
        max_ts = timestamps[-1]
        num_bins = int((max_ts - min_ts) / bin_size) + 1
        
        share_counts = np.zeros(num_bins)
        for ts in timestamps:
            bin_idx = int((ts - min_ts) / bin_size)
            if 0 <= bin_idx < num_bins:
                share_counts[bin_idx] += 1

        # FFT
        N = len(share_counts)
        yf = fft(share_counts)
        xf = fftfreq(N, bin_size)[:N//2]
        magnitudes = 2.0/N * np.abs(yf[0:N//2])
        
        pico_idx = np.argmax(magnitudes[1:]) + 1
        mag_pico = float(magnitudes[pico_idx])
        promedio = float(np.mean(share_counts))

        # Sello PQ del diagnóstico: ML-DSA-65 (FIPS 204) = integridad verificable.
        # (El bloque ML-KEM anterior era código muerto: un KEM da confidencialidad,
        #  no integridad, y su reporte nunca se usaba. Ver core/pq_verdict.py)
        ratio = (mag_pico / promedio) if promedio > 0 else 0.0
        _record = None
        try:
            from core.pq_verdict import seal_verdict
            _record = seal_verdict({
                "check": "pq_fft_health",
                "status": "FRAUDE_DETECTADO" if ratio > PQ_FFT_THRESHOLD else "NORMAL",
                "mag_pico": mag_pico, "promedio": promedio, "ratio": ratio,
                "threshold": PQ_FFT_THRESHOLD,
                "window_lines": len(recent_lines),
                "ts": datetime.now(timezone.utc).isoformat(),
            })
            _audit = ROOT / "data" / "processed" / "pq_fft_audit.jsonl"
            _audit.parent.mkdir(parents=True, exist_ok=True)
            with _audit.open("a", encoding="utf-8") as _f:
                _f.write(json.dumps(_record) + "\n")
        except Exception as _e:
            print(f"⚠️ Sello PQ no emitido: {_e}")

        return bool(ratio > PQ_FFT_THRESHOLD), _record

    except Exception as e:
        print(f"⚠️ Error en chequeo PQ-FFT: {e}")
        return False, None
# ==============================================================================

def check_nonce_integrity():
    """Verificación determinista de producción: bloquea si hay nonces duplicados."""
    import json, hashlib, hmac
    from pathlib import Path
    from collections import defaultdict
    
    _sk_env = os.environ.get("T3OS_INTEGRITY_KEY")
    if _sk_env:
        SECRET_KEY = _sk_env.encode()
    else:
        _kf = Path.home() / ".t3os" / "keys" / "integrity.key"
        _kf.parent.mkdir(parents=True, exist_ok=True)
        if not _kf.exists():
            _kf.write_bytes(os.urandom(32))
            os.chmod(_kf, 0o600)
        SECRET_KEY = _kf.read_bytes()
    ruta_datos = ROOT / "data" / "processed" / "pulse_series.jsonl"
    
    if not ruta_datos.exists():
        return False # Si no hay datos, no bloqueamos por esto
        
    try:
        with open(ruta_datos, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Analizamos solo las últimas 5000 líneas para máxima eficiencia en producción
        recent_lines = lines[-5000:] if len(lines) > 5000 else lines
        seen = set()
        fraud_detected = False
        
        for line in recent_lines:
            try:
                data = json.loads(line)
                height = data.get('height')
                nonce = data.get('nonce')
                if height is not None and nonce is not None:
                    key = f"{height}:{nonce}"
                    if key in seen:
                        fraud_detected = True
                        break
                    seen.add(key)
            except json.JSONDecodeError:
                continue
                
        # Generar sello HMAC para el log de auditoría
        reporte = {"status": "FRAUDE" if fraud_detected else "VALIDO", "samples": len(seen)}
        sello = hmac.new(SECRET_KEY, json.dumps(reporte, sort_keys=True).encode('utf-8'), hashlib.sha256).hexdigest()
        
        # Guardar auditoría criptográfica
        audit_path = ROOT / "data" / "processed" / "nonce_integrity_audit.jsonl"
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with open(audit_path, 'a') as f:
            f.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), **reporte, "hmac": sello}) + "\n")
            
        return fraud_detected
    except Exception:
        return False # Fallo silencioso para no romper el bridge


def main():
    global MAX_CHANGE, MIN_CONFIDENCE

    # 🧠 MEMORIA Y ADAPTACIÓN (Se ejecuta SIEMPRE al inicio)
    gym_log = ROOT / "gym" / "data" / "ultimate_nutrition.jsonl"
    bridge_log = ROOT / "data" / "processed" / "bridge_decisions.jsonl"

    recent_errors = []
    if gym_log.exists():
        with gym_log.open("r") as f:
            lines = f.readlines()[-10:]
            for line in lines:
                try:
                    d = json.loads(line)
                    recent_errors.append(d.get("target_error", 0))
                except: pass

    avg_recent_error = sum(recent_errors) / len(recent_errors) if recent_errors else 0.0

    # 📈 EFICIENCIA: Leer la última muestra del gimnasio (Lectura robusta)
    efficiency_score = 0.0
    if gym_log.exists():
        try:
            with gym_log.open("r") as f:
                lines = [line.strip() for line in f.readlines() if line.strip()]
                if lines:
                    latest = json.loads(lines[-1])
                    efficiency_score = float(latest.get("fisica", {}).get("efficiency_score", 0.0))
        except Exception:
            efficiency_score = 0.0  # Fallback seguro

    # 🧠 FASE 2: Leer recomendación del Inkling
    inkling_action = "NINGUNA"
    inkling_confidence = "BAJA"
    inkling_predicted_error = 0.0
    rec_file = ROOT / "data/processed/inkling_recommendations.jsonl"
    if rec_file.exists():
        try:
            with open(rec_file, "r") as f:
                lines = [line.strip() for line in f.readlines() if line.strip()]
                if lines:
                    latest_rec = json.loads(lines[-1])
                    inkling_action = latest_rec.get("action", "NINGUNA")
                    inkling_confidence = latest_rec.get("confidence", "BAJA")
                    inkling_predicted_error = latest_rec.get("predicted_error", 0.0)
        except: pass

    # 🕒 INTELIGENCIA TEMPORAL (Ventana 4:00 AM - 11:00 AM)
    # Basado en el análisis de hitos (EXP-090): El chip es más estable de madrugada.
    hora_actual = datetime.now().hour
    modo_matutino = (4 <= hora_actual < 11)
    
    if modo_matutino:
        print(f"🌅 [MODO MATUTINO] Hora: {hora_actual}:00. Aumentando agresividad.")
        # Aumentamos el margen de cambio y bajamos la exigencia de confianza
        MAX_CHANGE = min(15, MAX_CHANGE + 2)
        MIN_CONFIDENCE = max(1.0, MIN_CONFIDENCE - 1.0)
        
    if avg_recent_error < 0.5:
        dynamic_max_change = min(10, MAX_CHANGE + 1)
        dynamic_min_confidence = max(1.0, MIN_CONFIDENCE - 0.5)
        bridge_mood = "AGRESIVO (Sistema estable + Eficiente)" if efficiency_score > 50 else "AGRESIVO (Sistema estable)"
    elif avg_recent_error > 1.0:
        dynamic_max_change = max(2, MAX_CHANGE - 1)
        dynamic_min_confidence = min(5.0, MIN_CONFIDENCE + 1.0)
        bridge_mood = "CONSERVADOR (Error reciente detectado)"
    else:
        dynamic_max_change = MAX_CHANGE
        dynamic_min_confidence = MIN_CONFIDENCE
        bridge_mood = "ESTÁNDAR"

    # 🧠 FASE 2: El Bridge escucha al Inkling (ALTA o MEDIA confianza)
    try:
        if inkling_confidence in ["ALTA", "MEDIA"]:
            bridge_mood = f"INTELIGENTE (Inkling: {inkling_action})"
    except: pass

    # EXP-088 v2: Nash — riesgo cuántico alto o AMENAZA FRECUENCIAL => modo defensivo
    pq_threat_detected = False
    try:
        if ENABLE_PQ_FFT_MONITORING:
            pq_threat_detected, _pq_sealed = check_pq_fft_health()
            if pq_threat_detected and PQ_FFT_MODE == "enforce":
                from core.pq_verdict import verify_verdict
                if _pq_sealed and verify_verdict(_pq_sealed):
                    # Enforce: anomalía VERIFICADA sí modifica parámetros (antes solo etiquetaba el mood)
                    dynamic_max_change, dynamic_min_confidence, _ = apply_quantum_defense(
                        dynamic_max_change, dynamic_min_confidence, 1.0)
                    bridge_mood = "DEFENSIVO-PQ (anomalía frecuencial VERIFICADA)"
                else:
                    print("🚨 [PQ-FFT] enforce: veredicto sin sello válido → señal ignorada (fail-closed)")
                    pq_threat_detected = False
            elif pq_threat_detected:
                bridge_mood = "DEFENSIVO-PQ-SHADOW (anomalía detectada, solo telemetría)"
            
        if '_HAS_QUANTUM_SIM' in globals() and _HAS_QUANTUM_SIM:
            _q = compute_quantum_risk_score()
            dynamic_max_change, dynamic_min_confidence, _pq = apply_quantum_defense(
                dynamic_max_change, dynamic_min_confidence, _q)
            if _pq or pq_threat_detected:
                reason = "riesgo cuántico" if _pq else "anomalía frecuencial (shares zombis)"
                bridge_mood = f"DEFENSIVO-PQ ({reason} detectado)"
    except Exception:
        pass  # prioridad CERO romper el bridge

    # Guardar en diario de memoria (siempre)
    try:
        state = get_current_state()
        curr_freq = state.get("actualFrequency", 580)
        curr_temp = state.get("temp", 0)
        curr_err = state.get("errorPercentage", 0)
    except:
        curr_freq, curr_temp, curr_err = 580, 0, 0

    decision_log = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "current_freq": curr_freq,
        "temp": curr_temp,
        "error": curr_err,
        "avg_recent_error": round(avg_recent_error, 3),
        "dynamic_max_change": dynamic_max_change,
        "dynamic_min_confidence": round(dynamic_min_confidence, 2),
        "mood": bridge_mood,
        "efficiency_score": round(efficiency_score, 4),
        "pq_fft_threat": pq_threat_detected
    }
    bridge_log.parent.mkdir(parents=True, exist_ok=True)
    with bridge_log.open("a") as f:
        f.write(json.dumps(decision_log) + "\n")

    print(f"🧠 [AI BRIDGE] Humor: {bridge_mood} | Error: {avg_recent_error:.2f}% | Eficiencia: {efficiency_score:.2f} GH/W | Cambio Máx: {dynamic_max_change} MHz")

    # Actualizar los límites para este ciclo
    MAX_CHANGE = dynamic_max_change
    MIN_CONFIDENCE = dynamic_min_confidence
    # --- FIN DE INYECCIÓN ---

    # Verificar Cooldown (15 minutos)
    last_change = get_last_change_time()
    if last_change:
        now = datetime.now(timezone.utc)
        if last_change.tzinfo is None:
            last_change = last_change.replace(tzinfo=timezone.utc)
        elapsed = (now - last_change).total_seconds()
        if elapsed < 180: # 3 minutos (Reacción rápida)
            print(f"⏸️ IA en cooldown. Último cambio hace {elapsed/60:.1f} min. Esperando para evitar ruido.")
            return

    # Intentar leer al Campeón Evolutivo primero
    pred = get_evolve_prediction()

    if pred is not None:
        print("🧬 Usando predicción del Campeón Evolutivo.")
    else:
        print("🛑 Campeón no disponible o desactualizado; no se actúa (sin respaldo).")
        pred = None

    if pred is None:
        print("⏳ Sin predicciones de la IA. Esperando...")
        return

    try:
        state = get_current_state()
    except Exception as e:
        print(f"❌ Error conectando al Bitaxe: {e}")
        return

    current_hr = state.get("hashRate_10m", 0)
    current_freq = state.get("actualFrequency", 580)

    # RESCATE: Si estamos por debajo del mínimo, subir inmediatamente
    if current_freq < MIN_FREQ:
        print(f"🛡️ Rescate: Freq actual ({current_freq}) < MIN_FREQ ({MIN_FREQ}). Subiendo a {MIN_FREQ}.")
        apply_change(MIN_FREQ, "Rescate de límite mínimo")
        with open("data/processed/last_freq_change.txt", "w") as f: f.write(str(time.time()))
        return

    temp = state.get("temp", 0)
    vr_temp = state.get("vrTemp", 0)
    error = state.get("errorPercentage", 0)


    # 3. VERIFICACIÓN DETERMINISTA DE INTEGRIDAD (PRODUCCIÓN)
    nonce_fraud = check_nonce_integrity()
    if nonce_fraud:
        print("🚫 BLOQUEO DE SEGURIDAD: Nonces duplicados detectados. Trabajo fabricado o corrupto.")
        print("🛡️ IA bloqueada para proteger el hardware de decisiones basadas en datos falsos.")
        return

    # 1. Verificar seguridad del hardware
    if temp > 58 or vr_temp > 72 or error > 1.5:
        print(f"🛡️ IA bloqueada por seguridad (Temp={temp}°C, VRM={vr_temp}°C, Err={error}%)")
        return

    # 2. Calcular diferencia porcentual
    if current_hr == 0: return
    diff_pct = ((pred - current_hr) / current_hr) * 100

    # 2.1. Límite de Cordura (Sanity Check): Ignorar outliers absurdos (> 15%)
    if abs(diff_pct) > 15.0:
        print(f"⚠️ IA ignoró predicción absurda (diff={diff_pct:.1f}%). Posible outlier de datos.")
        return

    # 2.2. Periodo de Enfriamiento (Cooldown): Máximo 1 cambio cada 30 minutos
    cooldown_file = "data/processed/last_freq_change.txt"
    cooldown_seconds = 30 * 60  # 30 minutos
    now = time.time()

    if os.path.exists(cooldown_file):
        with open(cooldown_file, 'r') as f:
            last_change = float(f.read().strip())
        if now - last_change < cooldown_seconds:
            mins_left = int((cooldown_seconds - (now - last_change)) / 60)
            print(f"⏳ IA en periodo de enfriamiento. Esperar {mins_left} min antes del próximo ajuste.")
            return


    # FIX: return incondicional eliminado (placeholder olvidado que mataba todo el flujo)



    # 4. FILTRO DE RESONANCIA COLIBRÍ (La Verdad en Tiempo Real)
    # Evalúa la coherencia de los últimos shares reales en el archivo de logs.
    resonance_state = resonance_engine.evaluate_current_state()
    
    if not resonance_state['is_resonant']:
        print(f"🚫 COLIBRÍ: Resonancia baja (Score: {resonance_state['truth_score']:.2f}, CV: {resonance_state['cv']:.2f}). Señal artificial detectada en shares.")
        print("🛡️ IA bloqueada: No se actuará sobre datos con coherencia física comprometida.")
        return

    # 3. Decidir acción (TEOS v2: Inkling 2 + Maxwell con Fallback garantizado)
    inkling_decision, inkling_conf = get_inkling2_decision()

    action_taken = False
    if inkling_decision is not None and inkling_conf > 0.60:
        if inkling_decision == "INCREASE" and current_freq < MAX_FREQ:
            new_freq = min(current_freq + MAX_CHANGE, MAX_FREQ)
            apply_change(new_freq, f"TEOSv2 (Inkling2) aumenta +5 MHz (Conf: {inkling_conf:.1%})")
            with open("data/processed/last_freq_change.txt", "w") as f: f.write(str(time.time()))
            action_taken = True
        elif inkling_decision == "REDUCE" and current_freq > MIN_FREQ:
            new_freq = max(current_freq - MAX_CHANGE, MIN_FREQ)
            apply_change(new_freq, f"TEOSv2 (Inkling2) reduce -5 MHz (Conf: {inkling_conf:.1%})")
            with open("data/processed/last_freq_change.txt", "w") as f: f.write(str(time.time()))
            action_taken = True

    if not action_taken:
        # FALLBACK: Lógica original de ai_bridge (diff_pct)
        if diff_pct > MIN_CONFIDENCE and current_freq < MAX_FREQ:
            new_freq = min(current_freq + MAX_CHANGE, MAX_FREQ)
            if new_freq != current_freq:
                apply_change(new_freq, f"IA predice +{diff_pct:.1f}% → +5 MHz")
                with open("data/processed/last_freq_change.txt", "w") as f: f.write(str(time.time()))
        elif diff_pct < -MIN_CONFIDENCE and current_freq > MIN_FREQ:
            new_freq = max(current_freq - MAX_CHANGE, MIN_FREQ)
            if new_freq != current_freq:
                apply_change(new_freq, f"IA predice {diff_pct:.1f}% → -5 MHz")
                with open("data/processed/last_freq_change.txt", "w") as f: f.write(str(time.time()))
        else:
            print(f"⏸️ IA no actúa (diff={diff_pct:.1f}%, freq={current_freq} MHz, Inkling conf={inkling_conf:.1%})")

if __name__ == "__main__":
    main()
