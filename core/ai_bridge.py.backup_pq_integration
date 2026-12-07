#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
import os, time

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))
from tools.teos_v2_integration import get_inkling2_decision

# === EXP-088: Integración de Riesgo Cuántico ===
try:
    from gym.quantum_chip_sim import compute_quantum_risk_score
    _HAS_QUANTUM_SIM = True
except ImportError:
    _HAS_QUANTUM_SIM = False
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
    if not LOG_PATH.exists(): return None
    with LOG_PATH.open("r", encoding="utf-8") as f:
        lines = f.readlines()
        if not lines: return None
        try:
            last = json.loads(lines[-1])
            ts = last.get("timestamp")
            if ts:
                return datetime.fromisoformat(ts)
        except: pass
    return None

def apply_quantum_defense(dynamic_max_change, dynamic_min_confidence, q_risk, threshold=0.4):
    """EXP-088 v2 (Nash): ante riesgo cuántico alto, priorizar estabilidad.
    Escala real del bridge: min_confidence 1.0-5.0, max_change 2-10 MHz."""
    if q_risk > threshold:
        return max(2, dynamic_max_change - 1), min(5.0, dynamic_min_confidence + 1.0), True
    return dynamic_max_change, dynamic_min_confidence, False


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

    
    # EXP-088 v2: Nash — riesgo cuántico alto => modo defensivo
    try:
        if '_HAS_QUANTUM_SIM' in globals() and _HAS_QUANTUM_SIM:
            _q = compute_quantum_risk_score()
            dynamic_max_change, dynamic_min_confidence, _pq = apply_quantum_defense(
                dynamic_max_change, dynamic_min_confidence, _q)
            if _pq:
                bridge_mood = f"DEFENSIVO-PQ (riesgo {_q:.2f})"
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
        "efficiency_score": round(efficiency_score, 4)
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
