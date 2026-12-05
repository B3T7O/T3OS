#!/usr/bin/env python3
"""
EXP-064: El Hombro (Telemetry Collector)
Corre en background cada 30s. Extrae los datos del Bitaxe (dominios, temp, hashrate)
y los guarda limpios en un JSONL para que el AI Bridge los consuma sin esfuerzo.
"""
import json
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "data" / "processed" / "telemetry_domains.jsonl"
BITAXE_IP = "192.168.18.45"

def fetch_data():
    try:
        with urllib.request.urlopen(f"http://{BITAXE_IP}/api/system/info", timeout=10) as r:
            return json.loads(r.read())
    except Exception:
        return None

def extract_domains(d):
    """Busca los dominios en todas las ubicaciones posibles."""
    if not d: return []
    # 1. En la raíz (como vimos con el grep)
    if "domains" in d and isinstance(d["domains"], list):
        return d["domains"]
    # 2. Dentro de hashRate
    if isinstance(d.get("hashRate"), dict) and "domains" in d["hashRate"]:
        return d["hashRate"]["domains"]
    # 3. Dentro de asic
    if isinstance(d.get("asic"), dict) and "domains" in d["asic"]:
        return d["asic"]["domains"]
    return []

def main():
    print("🦾 Colector de Telemetría (El Hombro) iniciado.")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    
    while True:
        d = fetch_data()
        if d:
            domains = extract_domains(d)
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "hashRate_total": d.get("hashRate", 0),
                "temp": d.get("temp", 0),
                "vrTemp": d.get("vrTemp", 0),
                "domains": domains,
                "domains_ok": len(domains) == 4
            }
            
            with OUTPUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
            
            if domains:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Dominios capturados: {[round(x) for x in domains]}")
            else:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ API no reportó dominios, pero guardé temp y hashrate.")
        else:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ Bitaxe no responde.")
            
        time.sleep(30)

if __name__ == "__main__":
    main()
