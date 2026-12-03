#!/usr/bin/env python3
"""
EXP-076: DATA FUSION (Fusión Total para el Gimnasio)
Une: Física (Maxwell), Matemáticas (Euler, Riemann), Cripto (Taproot/SegWit), 
Rete Engine y Telemetría (Bitaxe) en un solo Feature Vector.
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
        with open(path, "r") as f:
            lines = f.readlines()
            return [json.loads(l) for l in lines[-n:]]
    except: return []

def main():
    print("🍎 INICIANDO FUSIÓN DE DATOS (GIMNASIO EXP-076)...")
    
    bitaxe = fetch_bitaxe()
    crypto = load_json(AUDIT_DATA / "crypto_audit.json")
    network = load_json(RAW_DATA / "network_context.json")
    rete = load_last_jsonl(RAW_DATA / "rete_decisions.jsonl", n=1)
    rete_val = rete[0] if rete else {}
    
    segwit_ok = crypto.get("segwit_validated", 0)
    taproot_ok = crypto.get("taproot_validated", 0)
    merkle_root = crypto.get("merkle_root", "0000...")
    merkle_score = int(merkle_root[:4], 16) if merkle_root and len(merkle_root) >= 4 else 0

    block_height = network.get("block_height", 0)
    mempool_size = network.get("mempool", {}).get("count", 0)

    domains = bitaxe["domains"]
    cv_domains = 0.0
    if len(domains) == 4 and sum(domains) > 0:
        mean_d = sum(domains) / 4
        stdev_d = math.sqrt(sum((x - mean_d)**2 for x in domains) / 4)
        cv_domains = round((stdev_d / mean_d) * 100, 2)

    maxwell_energy = round((bitaxe["voltage"]**2) / max(1, bitaxe["power"] * bitaxe["temp"]), 4)
    
    nonce_simulado = block_height
    euler_coprimo = math.gcd(nonce_simulado, PRIMO_EULER) == 1
    riemann_dist = round((nonce_simulado % 1000) / RIEMANN_ZERO, 4)

    comida = {
        "timestamp": os.popen('date -u +"%Y-%m-%dT%H:%M:%SZ"').read().strip(),
        "fisica": {
            "temp": bitaxe["temp"],
            "vrTemp": bitaxe["vrTemp"],
            "voltage": bitaxe["voltage"],
            "cv_dominios": cv_domains,
            "maxwell_energia": maxwell_energy
        },
        "matematicas": {
            "euler_coprimo": euler_coprimo,
            "riemann_dist": riemann_dist
        },
        "cripto": {
            "segwit_ok": segwit_ok,
            "taproot_ok": taproot_ok,
            "merkle_score": merkle_score
        },
        "red_y_logica": {
            "block_height": block_height,
            "mempool_size": mempool_size,
            "rete_decision": rete_val.get("decision", "none")
        },
        "target_error": bitaxe["error"]
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as f:
        f.write(json.dumps(comida) + "\n")
        
    print(f"✅ Plato servido. Datos fusionados guardados en {OUT.name}")
    print(f"   📊 Física: Temp {comida['fisica']['temp']}°C | Maxwell {comida['fisica']['maxwell_energia']}")
    print(f"   🧮 Mates: Euler {comida['matematicas']['euler_coprimo']} | Riemann {comida['matematicas']['riemann_dist']}")
    print(f"   🔐 Cripto: Merkle Score {comida['cripto']['merkle_score']} | Taproot {comida['cripto']['taproot_ok']} txs")
    print(f"   🕸️ Red: Bloque #{comida['red_y_logica']['block_height']} | Rete: {comida['red_y_logica']['rete_decision']}")

if __name__ == "__main__":
    main()
