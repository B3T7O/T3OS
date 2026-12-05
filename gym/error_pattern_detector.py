#!/usr/bin/env python3
"""
DETECTOR DE PATRONES DE ERROR (Meta-Aprendizaje)
Analiza el historial del Bridge y del Gimnasio para encontrar patrones recurrentes
que llevan a errores. Los guarda en un "Anti-Pattern Ledger" para que el sistema
los consulte antes de actuar.
"""
import json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
BRIDGE_LOG = ROOT / "data" / "processed" / "bridge_decisions.jsonl"
GYM_LOG = ROOT / "gym" / "data" / "ultimate_nutrition.jsonl"
PATTERNS_FILE = ROOT / "gym" / "data" / "error_patterns.json"

def load_jsonl(path):
    if not path.exists(): return []
    data = []
    with path.open("r") as f:
        for line in f:
            try: data.append(json.loads(line))
            except: pass
    return data

def detect_patterns():
    bridge_history = load_jsonl(BRIDGE_LOG)
    gym_history = load_jsonl(GYM_LOG)
    
    if len(bridge_history) < 5 or len(gym_history) < 5:
        print("⏳ Insuficiente historial para detectar patrones (mínimo 5 entradas).")
        return {}
    
    # Cruzar datos: para cada decisión del Bridge, ver qué pasó después en el gimnasio
    patterns = defaultdict(lambda: {"occurrences": 0, "errors_after": 0, "context_examples": []})
    
    for i, decision in enumerate(bridge_history[-50:]):  # Últimas 50 decisiones
        mood = decision.get("mood", "UNKNOWN")
        avg_err = decision.get("avg_recent_error", 0)
        temp = decision.get("temp", 0)
        error = decision.get("error", 0)
        
        # Buscar la muestra del gimnasio más cercana en tiempo
        dec_ts = decision.get("timestamp", "")
        closest_gym = None
        for gym in gym_history:
            if gym.get("timestamp", "") > dec_ts:
                closest_gym = gym
                break
        
        if not closest_gym: continue
        
        # ¿Hubo error después de esta decisión?
        target_err = closest_gym.get("target_error", 0)
        error_occurred = target_err > 1.0
        
        # Crear "firma" del patrón
        temp_bucket = "HOT" if temp > 55 else ("WARM" if temp > 45 else "COOL")
        err_bucket = "HIGH" if avg_err > 1.0 else ("MED" if avg_err > 0.5 else "LOW")
        mood_short = mood.split()[0]  # AGRESIVO, CONSERVADOR, ESTÁNDAR
        
        pattern_key = f"{temp_bucket}_{err_bucket}_{mood_short}"
        patterns[pattern_key]["occurrences"] += 1
        if error_occurred:
            patterns[pattern_key]["errors_after"] += 1
            if len(patterns[pattern_key]["context_examples"]) < 3:
                patterns[pattern_key]["context_examples"].append({
                    "temp": temp, "error": error, "avg_err": avg_err, "target_err": target_err
                })
    
    # Calcular tasa de error por patrón y filtrar los significativos
    significant_patterns = {}
    for key, data in patterns.items():
        if data["occurrences"] >= 3:  # Al menos 3 ocurrencias para ser significativo
            error_rate = data["errors_after"] / data["occurrences"]
            if error_rate > 0.5:  # Más del 50% de las veces falla
                significant_patterns[key] = {
                    "occurrences": data["occurrences"],
                    "error_rate": round(error_rate, 2),
                    "warning": f"⚠️ EVITAR: {key} falla {int(error_rate*100)}% de las veces",
                    "examples": data["context_examples"]
                }
    
    # Guardar los patrones detectados
    PATTERNS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PATTERNS_FILE.write_text(json.dumps(significant_patterns, indent=2))
    
    print(f"🔍 PATRONES DETECTADOS: {len(significant_patterns)} patrones de error recurrentes")
    for key, data in significant_patterns.items():
        print(f"   {data['warning']} ({data['occurrences']} ocurrencias)")
    
    return significant_patterns

if __name__ == "__main__":
    detect_patterns()
