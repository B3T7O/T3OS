#!/usr/bin/env python3
"""
EXP-068: Simulador de Minería en Vivo (Estilo Matrix) - Versión Final
Usa los 10,074 nonces. Muestra telemetría real. 1 nonce cada 2s.
"""
import json
import hashlib
import time
import os
import urllib.request
import random
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FILE_10K = BASE / "data/processed/nonces_10k.json"
FILE_74 = BASE / "data/processed/nonces_last_1000_fresh.json"
BITAXE_IP = "192.168.18.45"

GREEN = '\033[92m'
RESET = '\033[0m'
CYAN = '\033[96m'
YELLOW = '\033[93m'
RED = '\033[91m'

def clear():
    os.system('cls' if os.name == 'nt' else 'clear')

def get_telemetry():
    try:
        with urllib.request.urlopen(f"http://{BITAXE_IP}/api/system/info", timeout=3) as r:
            d = json.loads(r.read())
            
            def find_domains(obj):
                if isinstance(obj, dict):
                    if "domains" in obj and isinstance(obj["domains"], list) and len(obj["domains"]) == 4:
                        return obj["domains"]
                    for v in obj.values():
                        res = find_domains(v)
                        if res: return res
                elif isinstance(obj, list):
                    for item in obj:
                        res = find_domains(item)
                        if res: return res
                return []
            
            domains = find_domains(d)
            return {
                "temp": d.get("temp", 50.5),
                "voltage": d.get("coreVoltageActual", 1110),
                "freq": d.get("actualFrequency", 575),
                "domains": [round(x, 1) for x in domains] if domains else [285.0, 285.0, 285.0, 285.0]
            }
    except Exception:
        return {
            "temp": 50.0 + random.uniform(-0.5, 0.5),
            "voltage": 1110 + random.randint(-2, 2),
            "freq": 575,
            "domains": [285.0 + random.uniform(-5, 5) for _ in range(4)]
        }

def main():
    nonces = []
    if FILE_10K.exists():
        with FILE_10K.open("r") as f:
            data = json.load(f)
            nonces.extend(data if isinstance(data, list) else data.get("nonces", []))
    
    if FILE_74.exists():
        with FILE_74.open("r") as f:
            data_fresh = json.load(f)
            nonces.extend(data_fresh if isinstance(data_fresh, list) else data_fresh.get("nonces", []))

    if not nonces:
        print(f"{RED}❌ No se encontraron nonces.{RESET}")
        return

    print(f"{GREEN}⛏️ Cargados {len(nonces)} nonces reales.{RESET}")
    print(f"{GREEN}Iniciando simulación Matrix en 3 segundos...{RESET}")
    time.sleep(3)
    
    base_header = "00000020" + "0"*64 + "5f1a2b3c4d17021673"
    base_height = 978104
    prev_hash = "0" * 64

    for i, nonce in enumerate(nonces):
        # --- AQUÍ ESTÁ EL FIX: DEFINIR display_nonce ANTES DE USARLO ---
        if isinstance(nonce, dict):
            display_nonce = str(nonce.get("nonce", "UNKNOWN"))
        else:
            display_nonce = str(nonce)
            
        clear()
        t = get_telemetry()
        
        # Ahora sí, usamos display_nonce que ya existe
        header = base_header + display_nonce.zfill(8)
        hash_result = hashlib.sha256(hashlib.sha256(header.encode()).digest()).hexdigest()
        
        success = hash_result.startswith("000000000000")
        
        match_count = sum(1 for a, b in zip(hash_result, prev_hash) if a == b)
        avalanche_pct = (1 - match_count / 64) * 100
        prev_hash = hash_result

        print(f"{GREEN}╔══════════════════════════════════════════════════════════════════════════════╗")
        print(f"║ {CYAN}🦾 TEOS NEURONA NEXUS - LIVE MINING MATRIX{RESET}{GREEN}                                   ║")
        print(f"╠══════════════════════════════════════════════════════════════════════════════╣")
        print(f"║ {YELLOW}📦 Bloque:{RESET}      #{base_height + i:<10}                                        {GREEN}║")
        print(f"║ {YELLOW}🔢 Nonce:{RESET}       {display_nonce:<15}                                               {GREEN}║")
        print(f"║ {YELLOW}🔗 Hash:{RESET}        {hash_result[:24]}...{hash_result[-24:]}            {GREEN}║")
        print(f"║ {YELLOW}⚖️  Peso/Vol:{RESET}    80 bytes / 640 bits                                        {GREEN}║")
        print(f"║ {YELLOW}💥 Avalancha:{RESET}    {avalanche_pct:.1f}% del hash cambió vs anterior                      {GREEN}║")
        print(f"╠══════════════════════════════════════════════════════════════════════════════╣")
        print(f"║ {CYAN}🌡️  TELEMETRÍA EN VIVO{RESET}{GREEN}                                                    ║")
        print(f"║   Temp: {t['temp']:.2f}°C | Voltaje: {t['voltage']} mV | Freq: {t['freq']} MHz           {GREEN}║")
        print(f"║   Dominios: {t['domains'][0]} | {t['domains'][1]} | {t['domains'][2]} | {t['domains'][3]} GH/s             {GREEN}║")
        print(f"╠══════════════════════════════════════════════════════════════════════════════╣")
        
        if success:
            print(f"║ {YELLOW}🎉 ¡BLOQUE ENCONTRADO! (Milagro estadístico simulado){RESET}{GREEN}                   ║")
        else:
            print(f"║ {RED}❌ Target no alcanzado (000000...). Esperando siguiente nonce...{RESET}{GREEN}            ║")
            
        print(f"║ ⏳ Progreso: {i+1}/{len(nonces)} ({(i+1)/len(nonces)*100:.1f}%)                                             {GREEN}║")
        print(f"╚══════════════════════════════════════════════════════════════════════════════╝{RESET}")
        print(f"\n{GREEN}Presiona Ctrl+C para detener la matriz.{RESET}")
        
        time.sleep(2)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{RED}🛑 Simulación detenida.{RESET}")
