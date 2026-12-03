#!/usr/bin/env python3
"""
EXP-076: DATA FUSION (Fusión Total para el Gimnasio)
INTEGRACIÓN REAL: Lee Meta-Learner y Nonces reales (soporta hex y decimal).
"""
import json
import math
import os
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW_DATA = BASE / "data/processed"
AUDIT_DATA = BASE / "data/audit"
OUT = BASE / "gym/data/ultimate_nutrition.jsonl"

RIEMANN_ZERO = 14.134725
PRIMO_EULER = 1009

def fetch_bitaxe():
    try:
        with urllib.request.urlopen("http://192.168.18.45/api/system/info", timeout=3) as r:
            d = json.loads(r.read())
        return {
            "temp": d.get("temp", 50),
            "vrTemp": d.get("vrTemp", 60),
            "voltage": d.get("coreVoltageActual", 1100),
            "power": d.get("power", 20),
            "freq": d.get("frequency", 590),
            "error": d.get("errorPercentage", 0),
            "domains": d.get("hashrateMonitor", {}).get("asics", [{}])[0].get("domains", [0,0,0,0])
        }
    except:
        return {"temp": 50, "vrTemp": 60, "voltage": 1100, "power": 20, "freq": 590, "error": 0, "domains": [0,0,0,0]}

def load_json(path):
    try: return json.loads(Path(path).read_text())
    except: return {}

def load_last_jsonl(path, n=1):
    try:
        # MODO COLIBRÍ: Lectura segura con tail para no saturar RAM
        import subprocess
        result = subprocess.run(['tail', '-n', str(n), str(path)], capture_output=True, text=True)
        lines = [line.strip() for line in result.stdout.split('\n') if line.strip()]
        return [json.loads(l) for l in lines]
    except: return []

def main():
    print("🍎 INICIANDO FUSIÓN DE DATOS (GIMNASIO EXP-076)...")

    bitaxe = fetch_bitaxe()
    crypto = load_json(AUDIT_DATA / "crypto_audit.json")
    network = load_json(RAW_DATA / "network_context.json")
    rete = load_last_jsonl(RAW_DATA / "rete_decisions.jsonl", n=1)
    rete_val = rete[0] if rete else {}
    
    # 🔌 INTEGRACIÓN REAL: Latency Sniper
    latency_data = load_last_jsonl(RAW_DATA / "latency_sniper_rt.jsonl", n=1)
    latency_info = latency_data[0] if latency_data else {}
    latency_ms = latency_info.get("latency_ms") or latency_info.get("rtt") or latency_info.get("ping") or 0

    
    # 🔌 INTEGRACIÓN REAL: Meta-Learner y Nonces
    meta_learner_data = load_last_jsonl(RAW_DATA / "meta_learner_recommendations.jsonl", n=1)
    meta_val = meta_learner_data[0] if meta_learner_data else {}
    
    nonces_data = load_json(RAW_DATA / "nonces_last_1000_fresh.json")
    if not nonces_data:
        nonces_data = load_json(RAW_DATA / "nonces_10k.json")

    segwit_ok = crypto.get("segwit_validated", 0)
    taproot_ok = crypto.get("taproot_validated", 0)
    merkle_root = crypto.get("merkle_root", "0000...")
    merkle_score = int(merkle_root[:4], 16) if isinstance(merkle_root, str) and len(merkle_root) >= 4 else 0

    block_height = network.get("block_height", 0) if isinstance(network, dict) else 0
    mempool_size = network.get("mempool", {}).get("count", 0) if isinstance(network, dict) else 0

    domains = bitaxe["domains"]
    cv_domains = 0.0
    if len(domains) == 4 and sum(domains) > 0:
        mean_d = sum(domains) / 4
        stdev_d = math.sqrt(sum((x - mean_d)**2 for x in domains) / 4)
        cv_domains = round((stdev_d / mean_d) * 100, 2)

    maxwell_energy = round((bitaxe["voltage"]**2) / max(1, bitaxe["power"] * bitaxe["temp"]), 4)
    
    # 📈 EFICIENCIA (Profitabilidad): GH/s por Watt
    hashrate_ghs = bitaxe.get("hashrate_10m", 0) or bitaxe.get("freq", 590) * 2.1  # Estimación si no disponible
    power_w = bitaxe.get("power", 20)
    efficiency_score = round(hashrate_ghs / max(1, power_w), 4) if power_w > 0 else 0.0

    # 🧠 MATEMÁTICAS REALES (Blindado contra hexadecimales '08599F40' y formatos mixtos)
    nonce_int = block_height  # fallback por defecto
    raw_val = block_height
    
    if nonces_data:
        try:
            if isinstance(nonces_data, list) and len(nonces_data) > 0:
                ultimo = nonces_data[-1]
                raw_val = ultimo.get("nonce") if isinstance(ultimo, dict) else ultimo
            elif isinstance(nonces_data, dict):
                if "nonces" in nonces_data and isinstance(nonces_data["nonces"], list) and len(nonces_data["nonces"]) > 0:
                    raw_val = nonces_data["nonces"][-1]
                else:
                    raw_val = nonces_data.get("nonce")
            
            if raw_val is not None:
                s_val = str(raw_val).strip()
                # Intentar base 10 primero. Si falla (porque tiene letras A-F de hex), usar base 16.
                try:
                    nonce_int = int(s_val, 10)
                except ValueError:
                    nonce_int = int(s_val, 16)
        except Exception:
            nonce_int = block_height

    # Aseguramos que sea un entero positivo para las matemáticas
    nonce_int = abs(int(nonce_int))
    if nonce_int == 0:
        nonce_int = 1
        
    euler_coprimo = math.gcd(nonce_int, PRIMO_EULER) == 1
    riemann_dist = round((nonce_int % 1000) / RIEMANN_ZERO, 4)
    
    # 📊 Datos del Meta-Learner
    meta_ape = meta_val.get("evolve_champion_ape", 0.0) if isinstance(meta_val, dict) else 0.0
    meta_ref_1h = meta_val.get("evolve_weights", {}).get("referencia_1h", 0.0) if isinstance(meta_val, dict) else 0.0

    comida = {
        "timestamp": os.popen('date -u +"%Y-%m-%dT%H:%M:%SZ"').read().strip(),
        "fisica": {
            "temp": bitaxe["temp"],
            "vrTemp": bitaxe["vrTemp"],
            "voltage": bitaxe["voltage"],
            "cv_dominios": cv_domains,
            "maxwell_energia": maxwell_energy,
            "efficiency_score": efficiency_score
        },
        "matematicas": {
            "euler_coprimo": euler_coprimo,
            "riemann_dist": riemann_dist,
            "nonce_real": str(raw_val)
        },
        "meta_learner": {
            "ape_mean": meta_ape,
            "referencia_1h": meta_ref_1h,
            "metodo_ganador": meta_val.get("recommended_method", "none") if isinstance(meta_val, dict) else "none"
        },
        "cripto": {
            "segwit_ok": segwit_ok,
            "taproot_ok": taproot_ok,
            "merkle_score": merkle_score
        },
        "red_y_logica": {
            "block_height": block_height,
            "mempool_size": mempool_size,
            "latency_ms": latency_ms,
            "rete_decision": (rete_val.get("rule") or "none") if isinstance(rete_val, dict) else "none",
            "rete_action": (rete_val.get("action", {}).get("type") or "none") if isinstance(rete_val, dict) and isinstance(rete_val.get("action"), dict) else "none"
        },
        "target_error": bitaxe["error"]
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as f:
        f.write(json.dumps(comida) + "\n")

    print(f"✅ Plato servido. Datos fusionados guardados en {OUT.name}")
    print(f"   📊 Física: Temp {comida['fisica']['temp']}°C | Maxwell {comida['fisica']['maxwell_energia']} | Eficiencia: {comida['fisica']['efficiency_score']} GH/W")
    print(f"   🧮 Mates REALES: Nonce {comida['matematicas']['nonce_real']} | Euler {euler_coprimo} | Riemann {riemann_dist}")
    print(f"   📈 Meta-Learner: APE {meta_ape:.4f} | Ref 1h {meta_ref_1h:.4f} | Método: {comida["meta_learner"]["metodo_ganador"]}")
    print(f"   🔐 Cripto: Merkle Score {comida['cripto']['merkle_score']} | Taproot {comida['cripto']['taproot_ok']} txs")
    print(f"   🕸️ Red: Bloque #{comida['red_y_logica']['block_height']} | Rete: {comida['red_y_logica']['rete_decision']} | Latencia: {comida['red_y_logica']['latency_ms']} ms")

if __name__ == "__main__":
    main()
