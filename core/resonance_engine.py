"""
Motor de Resonancia 'Colibrí' v4.0 (T3OS)
Stateless: Lee directamente los últimos timestamps de shares del archivo.
Métrica validada: Coeficiente de Variación (CV) para detectar procesos de Poisson.
"""
import numpy as np
import json
from pathlib import Path
from datetime import datetime, timezone

try:
    from gym.quantum_chip_sim import compute_quantum_risk_score
    _HAS_QUANTUM_CHIP = True
except ImportError:
    _HAS_QUANTUM_CHIP = False

def calculate_truth_score(deltas):
    if len(deltas) < 16:
        return 1.0, 0.0
    arr = np.array(deltas)
    mean = np.mean(arr)
    if mean < 1e-9:
        return 1.0, 0.0
    std = np.std(arr)
    cv = std / mean
    if 0.6 <= cv <= 1.4:
        distance_from_optimal = abs(cv - 1.0) / 0.4
        truth_score = max(0.0, 1.0 - distance_from_optimal)
    else:
        truth_score = max(0.0, 1.0 - (abs(cv - 1.0) / 2.0))
    return float(np.clip(truth_score, 0.0, 1.0)), float(cv)

class ColibriResonanceEngine:
    def __init__(self, shares_log_path=None, window_size=256):
        self.window_size = window_size
        base_dir = Path(__file__).resolve().parent.parent
        self.shares_log_path = shares_log_path or (base_dir / "data" / "processed" / "pulse_series.jsonl")
        self.log_path = base_dir / "data" / "processed" / "colibri_truth.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def evaluate_current_state(self) -> dict:
        """Lee los últimos timestamps del archivo y evalúa la resonancia."""
        if not self.shares_log_path.exists():
            return {"truth_score": 1.0, "cv": 0.0, "status": "NO_DATA", "is_resonant": True}
        
        try:
            # Leer las últimas líneas del archivo de shares
            with open(self.shares_log_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            recent_lines = lines[-self.window_size:] if len(lines) > self.window_size else lines
            
            timestamps = []
            for line in recent_lines:
                try:
                    data = json.loads(line)
                    ts = data.get('timestamp')
                    if ts is not None:
                        timestamps.append(float(ts))
                except:
                    continue
            
            timestamps.sort()
            
            # Calcular deltas entre shares reales
            deltas = [timestamps[i] - timestamps[i-1] for i in range(1, len(timestamps)) if timestamps[i] - timestamps[i-1] > 0.001]
            
            if len(deltas) < 16:
                truth_score, cv = 1.0, 0.0
                status = "INSUFICIENT_DATA"
            else:
                truth_score, cv = calculate_truth_score(deltas)
                status = "ANOMALIA_DETECTADA" if truth_score < 0.5 else "RESONANCIA_ESTABLE"
                
            quantum_risk = compute_quantum_risk_score() if _HAS_QUANTUM_CHIP else 0.0
            
            # Registro para Inkling
            record = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "truth_score": round(truth_score, 4),
                "cv": round(cv, 4),
                "quantum_risk_score": round(quantum_risk, 4),
                "status": status,
                "samples": len(deltas)
            }
            with open(self.log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record) + '\n')
                
            return {
                "truth_score": round(truth_score, 4),
                "cv": round(cv, 4),
                "quantum_risk_score": round(quantum_risk, 4),
                "is_resonant": truth_score >= 0.5,
                "status": status,
                "samples": len(deltas)
            }
        except Exception as e:
            return {"truth_score": 1.0, "cv": 0.0, "status": f"ERROR: {str(e)}", "is_resonant": True}

resonance_engine = ColibriResonanceEngine()
