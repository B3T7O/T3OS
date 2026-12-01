#!/usr/bin/env python3
"""
Matemáticas de Feynman: Descubrimiento Simbólico de Leyes Físicas
Encuentra ecuaciones explícitas que relacionan temperatura con error.
"""
import numpy as np
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA_FILE = BASE / "data" / "processed" / "shadow_evaluation.jsonl"
OUTPUT_FILE = BASE / "data" / "processed" / "feynman_discovered_law.json"

def run_feynman_discovery():
    print("🧠 Feynman: Iniciando regresión simbólica sobre datos históricos...")
    
    if not DATA_FILE.exists():
        print(f"⚠️ Archivo no encontrado: {DATA_FILE}")
        return

    temps, errors = [], []
    with open(DATA_FILE, 'r') as f:
        for line in f:
            try:
                d = json.loads(line)
                temps.append(d.get("temp", 50.0))
                errors.append(d.get("err", 0.0))
            except json.JSONDecodeError:
                continue
                
    T = np.array(temps)
    E = np.array(errors)
    
    if len(T) < 10:
        print("⚠️ Menos de 10 muestras. Necesitas más datos.")
        return
    
    print(f"   Cargadas {len(T)} muestras válidas.")
    
    # Candidatos a fórmulas (Inspirados en física de semiconductores)
    candidates = {
        "Lineal": lambda t: np.polyfit(t, E, 1),
        "Cuadratica (Disipacion)": lambda t: np.polyfit(t, E, 2),
        "Exponencial (Arrhenius)": lambda t: np.polyfit(t, np.log(E + 1e-6), 1)
    }
    
    best_model = None
    best_score = float('inf')
    best_eq = ""
    
    # Evaluar candidatos (usando BIC simplificado: menor es mejor)
    for name, func in candidates.items():
        try:
            coeffs = func(T)
            if name == "Exponencial (Arrhenius)":
                pred_E = np.exp(np.polyval(coeffs, T)) - 1e-6
                complexity_penalty = 2
            else:
                pred_E = np.polyval(coeffs, T)
                complexity_penalty = len(coeffs)
            
            mse = np.mean((E - pred_E)**2)
            bic = len(T) * np.log(mse + 1e-6) + complexity_penalty * np.log(len(T))
            
            if bic < best_score:
                best_score = bic
                best_model = coeffs.tolist()
                best_eq = name
        except Exception:
            continue
            
    print(f"✅ Fórmula ganadora (Navaja de Ockham): {best_eq}")
    print(f"   Coeficientes: {np.round(best_model, 6).tolist()}")
    print(f"   Puntuación BIC (menor es mejor): {best_score:.2f}")
    
    # Guardar la "Ley Física" descubierta
    with open(OUTPUT_FILE, "w") as f:
        json.dump({"model": best_eq, "coeffs": best_model, "score": float(best_score)}, f, indent=2)
    print(f"💾 Ley guardada en {OUTPUT_FILE}")

if __name__ == "__main__":
    run_feynman_discovery()
