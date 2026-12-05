import json, time, math, random, logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

LOG_PATH = Path("gym/data/chip_sim.log")
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s", datefmt="%H:%M:%S", handlers=[logging.FileHandler(LOG_PATH), logging.StreamHandler()])
log = logging.getLogger("chip_sim")
RESULTS_PATH = Path("gym/data/chip_sim_results.jsonl")
TARGETS = [15, 21, 35, 77, 91, 143, 221]

def _try_shor_classical(n: int) -> Optional[Tuple[int, int]]:
    if n % 2 == 0: return 2, n // 2
    for _ in range(10):
        a = random.randint(2, n - 1)
        g = math.gcd(a, n)
        if g > 1: return g, n // g
        r, val = 1, a % n
        while val != 1:
            val = (val * a) % n; r += 1
            if r > n: break
        if r % 2 != 0: continue
        x = pow(a, r // 2, n)
        if x == n - 1: continue
        p = math.gcd(x - 1, n)
        if p > 1 and (n // p) > 1: return p, n // p
    return None

def factorize_with_chip(n: int) -> Dict:
    start = time.perf_counter()
    factors = _try_shor_classical(n)
    return {"n": n, "success": bool(factors), "factors": list(factors) if factors else None, "time_ms": round((time.perf_counter() - start) * 1000, 3)}

def run_chip_suite() -> List[Dict]:
    results = [factorize_with_chip(n) for n in TARGETS]
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_PATH, "a") as f: 
        f.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "results": results}) + "\n")
    return results

def get_ecdsa_quantum_extrapolation() -> dict:
    """Modelo de extrapolación de recursos cuánticos para romper ECDSA secp256k1."""
    curve_bits = 256
    logical_qubits_required = 9 * curve_bits  # ~2304 qubits lógicos
    t_gates_required = int(1.2e9) 
    current_logical_qubits = 5  # Línea base conservadora 2026
    gap_factor = logical_qubits_required / max(current_logical_qubits, 1)
    doubling_years = 4.0
    years_to_threat = doubling_years * math.log2(gap_factor)
    max_horizon = 40.0
    risk_score = max(0.0, min(1.0, 1.0 - (years_to_threat / max_horizon)))
    
    return {
        "target": "ECDSA secp256k1", "curve_bits": curve_bits,
        "logical_qubits_required": logical_qubits_required, "t_gates_required": t_gates_required,
        "current_logical_qubits_available": current_logical_qubits, "gap_factor": round(gap_factor, 2),
        "estimated_years_to_threat": round(years_to_threat, 1),
        "days_until_quantum_break": int(years_to_threat * 365.25),
        "quantum_risk_score": round(risk_score, 4),
        "strategy_recommendation": "monitor" if risk_score < 0.3 else ("prepare_migration" if risk_score < 0.7 else "immediate_pq_transition")
    }

def compute_quantum_risk_score() -> float:
    return get_ecdsa_quantum_extrapolation()["quantum_risk_score"]

if __name__ == "__main__":
    run_chip_suite()
    log.info(f"🎯 quantum_risk_score: {compute_quantum_risk_score()}")
