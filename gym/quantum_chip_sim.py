"""
EXP-088: Simulador de Chip Cuántico (Shor-lite)
"""
import json, time, math, random, logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

LOG_PATH = Path("gym/data/chip_sim.log")
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s", datefmt="%H:%M:%S",
    handlers=[logging.FileHandler(LOG_PATH), logging.StreamHandler()])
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
            val = (val * a) % n
            r += 1
            if r > n: break
        if r % 2 != 0: continue
        x = pow(a, r // 2, n)
        if x == n - 1: continue
        p, q = math.gcd(x - 1, n), n // math.gcd(x - 1, n)
        if p > 1 and q > 1 and p * q == n: return p, q
    return None

def _estimate_quantum_resources(n: int) -> Dict:
    bits = n.bit_length()
    return {"logical_qubits": 2 * bits + 3, "physical_qubits_est": (2 * bits + 3) * 1000, "circuit_depth": int(72 * bits**3), "bits": bits}

def factorize_with_chip(n: int) -> Dict:
    start = time.perf_counter()
    result = {"timestamp": datetime.now(timezone.utc).isoformat(), "n": n, "method": "shor_classical_sim", "factors": None, "success": False, "resources": _estimate_quantum_resources(n), "time_ms": 0.0, "error": None}
    try:
        factors = _try_shor_classical(n)
        if factors:
            result["factors"], result["success"] = list(factors), True
        else:
            result["error"] = "no_factors_found"
    except Exception as e:
        result["error"] = str(e)
    result["time_ms"] = round((time.perf_counter() - start) * 1000, 3)
    return result

def run_chip_suite() -> List[Dict]:
    log.info(f"🔬 Iniciando suite de chip cuántico sobre {len(TARGETS)} objetivos")
    results, successes = [], 0
    for n in TARGETS:
        r = factorize_with_chip(n)
        results.append(r)
        status = "✅" if r["success"] else "❌"
        factors_str = f"→ {r['factors'][0]} × {r['factors'][1]}" if r["success"] else f"({r.get('error', 'unknown')})"
        log.info(f"  {status} n={n:4d}  {factors_str:15s}  t={r['time_ms']:.3f}ms  qubits_lógicos={r['resources']['logical_qubits']}")
        if r["success"]: successes += 1
    
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_PATH, "a") as f:
        f.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "suite": "shor_lite", "targets": TARGETS, "successes": successes, "total": len(TARGETS), "success_rate": round(successes / len(TARGETS), 4), "results": results}) + "\n")
    log.info(f"🏁 Suite completada: {successes}/{len(TARGETS)} factorizaciones exitosas")
    return results

def compute_quantum_risk_score() -> float:
    ecdsa_bits, current_logical_qubits_available = 256, 5
    progress_ratio = current_logical_qubits_available / (6 * ecdsa_bits)
    score = 1 / (1 + math.exp(-0.3 * (math.log10(max(progress_ratio, 1e-12)) - math.log10(0.001))))
    return round(min(max(score, 0.0), 1.0), 4)

if __name__ == "__main__":
    run_chip_suite()
    log.info(f"🎯 quantum_risk_score para ECDSA secp256k1: {compute_quantum_risk_score()}")
