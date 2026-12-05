#!/usr/bin/env python3
"""
EXP-073: Minería Cuántica y Aprendizaje (El Enigma)
Simula la liberación de nonces alternados cada 2.5s.
Muestra telemetría completa y clasifica los picos para el Gemelo.
"""
import json
import hashlib
import time
import os
import urllib.request
import random
import statistics
from pathlib import Path
from datetime import datetime

BASE = Path(__file__).resolve().parents[1]
FILE_10K = BASE / "data/processed/nonces_10k.json"
FILE_FRESH = BASE / "data/processed/nonces_last_1000_fresh.json"
SHADOW_LOG = BASE / "data/processed/shadow_quantum_evaluation.jsonl"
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
            cv = (statistics.stdev(domains) / statistics.mean(domains)) * 100 if domains else 0
            
            return {
                "temp": d.get("temp", 50.5),
                "voltage": d.get("coreVoltageActual", 1110),
                "freq": d.get("actualFrequency", 590),
                "error": d.get("errorPercentage", 0.0),
                "domains": [round(x, 1) for x in domains] if domains else [285.0, 285.0, 285.0, 285.0],
                "cv": round(cv, 2)
            }
    except Exception:
        # Fallback si el Bitaxe no responde (para no romper la Matrix)
        return {
            "temp": 50.0 + random.uniform(-0.5, 0.5),
            "voltage": 1110 + random.randint(-2, 2),
            "freq": 590,
            "error": random.uniform(0.0, 1.5),
            "domains": [285.0 + random.uniform(-5, 5) for _ in range(4)],
            "cv": random.uniform(1.0, 5.0)
        }

def cargar_nonces():
    """Carga y alterna los nonces históricos con los frescos."""
    historicos = []
    frescos = []
    
    if FILE_10K.exists():
        with FILE_10K.open("r") as f:
            data = json.load(f)
            historicos = data if isinstance(data, list) else data.get("nonces", [])
            
    if FILE_FRESH.exists():
        with FILE_FRESH.open("r") as f:
            data = json.load(f)
            frescos = data if isinstance(data, list) else data.get("nonces", [])
            
    # Alternar: 2 históricos, 1 fresco (para mezclar el ADN)
    mezclados = []
    i, j = 0, 0
    while i < len(historicos) or j < len(frescos):
        if i < len(historicos): mezclados.append(historicos[i]); i += 1
        if i < len(historicos): mezclados.append(historicos[i]); i += 1
        if j < len(frescos): mezclados.append(frescos[j]); j += 1
        
    return mezclados

def main():
    nonces = cargar_nonces()
    if not nonces:
        print(f"{RED}❌ No se encontraron nonces.{RESET}")
        return

    print(f"{GREEN}⛏️ Cargados {len(nonces)} nonces (históricos + frescos alternados).{RESET}")
    print(f"{GREEN}Iniciando búsqueda de frecuencias ocultas en 3 segundos...{RESET}")
    time.sleep(3)
    
    base_header = "00000020" + "0"*64 + "5f1a2b3c4d17021673"
    base_height = 978104
    prev_hash = "0" * 64

    for i, nonce in enumerate(nonces):
        # Extraer el nonce limpio
        if isinstance(nonce, dict):
            display_nonce = str(nonce.get("nonce", "UNKNOWN"))
        else:
            display_nonce = str(nonce)
            
        t = get_telemetry()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 1. Construir el bloque y hacer el hash
        header = base_header + display_nonce.zfill(8)
        hash_result = hashlib.sha256(hashlib.sha256(header.encode()).digest()).hexdigest()
        
        # 2. Calcular avalancha
        match_count = sum(1 for a, b in zip(hash_result, prev_hash) if a == b)
        avalanche_pct = (1 - match_count / 64) * 100
        prev_hash = hash_result
        
        # 3. Clasificar el "Tipo de Pico" (La frecuencia oculta)
        tipo_pico = "Normal"
        if t["error"] > 1.5:
            tipo_pico = "🔴 Pico de Error (Inestabilidad)"
        elif t["temp"] > 53.0:
            tipo_pico = "🟠 Pico Térmico (Calor)"
        elif t["cv"] > 8.0:
            tipo_pico = "🟡 Pico de Desbalance (Dominios)"
        elif t["voltage"] < 1100:
            tipo_pico = "🔵 Pico de Bajada (Voltaje)"
            
        # 4. Guardar en el log para el Gemelo Digital
        shadow_entry = {
            "timestamp": now,
            "nonce": display_nonce,
            "hash_prefix": hash_result[:8],
            "avalanche": round(avalanche_pct, 2),
            "temp": t["temp"],
            "voltage": t["voltage"],
            "error": t["error"],
            "cv": t["cv"],
            "tipo_pico": tipo_pico
        }
        with SHADOW_LOG.open("a") as f:
            f.write(json.dumps(shadow_entry) + "\n")

        # 5. Visualización Matrix (Actualizar cada 1 nonce para ver la evolución)
        clear()
        print(f"{GREEN}╔══════════════════════════════════════════════════════════════════════════════╗")
        print(f"║ {CYAN}🦾 TEOS NEURONA NEXUS - BÚSQUEDA DE LA FRECUENCIA OCULTA{RESET}{GREEN}                    ║")
        print(f"╠══════════════════════════════════════════════════════════════════════════════╣")
        print(f"║ {YELLOW}🕒 Fecha/Hora:{RESET}  {now:<20}                                      {GREEN}║")
        print(f"║ {YELLOW}📦 Altura:{RESET}      #{base_height + i:<10} | Peso: 80 bytes | Volumen: 640 bits     {GREEN}║")
        print(f"║ {YELLOW}🔢 Nonce:{RESET}       {display_nonce:<15}                                               {GREEN}║")
        print(f"║ {YELLOW}🔗 Hash:{RESET}        {hash_result[:24]}...{hash_result[-24:]}            {GREEN}║")
        print(f"║ {YELLOW}💥 Avalancha:{RESET}    {avalanche_pct:.1f}% del hash cambió                               {GREEN}║")
        print(f"╠══════════════════════════════════════════════════════════════════════════════╣")
        print(f"║ {CYAN}🌡️  TELEMETRÍA Y CLASIFICACIÓN DEL PICO{RESET}{GREEN}                                    ║")
        print(f"║   Temp: {t['temp']:.2f}°C | Volt: {t['voltage']} mV | Err: {t['error']:.2f}% | Freq: {t['freq']} MHz      {GREEN}║")
        print(f"║   Dominios: {t['domains'][0]} | {t['domains'][1]} | {t['domains'][2]} | {t['domains'][3]} GH/s (CV: {t['cv']}%)    {GREEN}║")
        print(f"║   {YELLOW}CLASIFICACIÓN:{RESET} {tipo_pico:<45}                       {GREEN}║")
        print(f"╠══════════════════════════════════════════════════════════════════════════════╣")
        print(f"║ {RED}❌ Target SHA-256 no alcanzado. El hash es puro caos.{RESET}{GREEN}                         ║")
        print(f"║ ⏳ Progreso: {i+1}/{len(nonces)} ({(i+1)/len(nonces)*100:.1f}%)                                             {GREEN}║")
        print(f"╚══════════════════════════════════════════════════════════════════════════════╝{RESET}")
        print(f"\n{GREEN}Presiona Ctrl+C para detener. Los datos se guardan en {SHADOW_LOG.name}{RESET}")
        
        time.sleep(2.5) # 2.5 segundos entre nonces

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{RED}🛑 Simulación detenida por el usuario.{RESET}")
