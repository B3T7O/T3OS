#!/usr/bin/env python3
import json
import re
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent.parent
LOG_FILE = BASE / "data" / "processed" / "axeos_logs.json"
RAW_DATA = BASE / "data" / "raw" / "bitaxe_samples.marked.jsonl"

def analyze_asic_logs():
    print("=== 1. ANÁLISIS DE LOGS AXEOS (Buscando Chip Fantasma) ===")
    if not LOG_FILE.exists():
        print("❌ No se encontró axeos_logs.json")
        return
    
    asic_counts = Counter()
    core_counts = Counter()
    total_shares = 0
    
    # Regex para encontrar: ASIC nr: X, Core: Y/Z
    pattern = re.compile(r"ASIC nr:\s*(\d+).*?Core:\s*(\d+)/(\d+)")
    
    try:
        with LOG_FILE.open("r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            # Si es un JSON array (empieza con [)
            if content.strip().startswith("["):
                logs = json.loads(content)
                for entry in logs:
                    msg = entry.get("message", "")
                    match = pattern.search(msg)
                    if match:
                        asic = match.group(1)
                        core = f"{match.group(2)}/{match.group(3)}"
                        asic_counts[asic] += 1
                        core_counts[core] += 1
                        total_shares += 1
            else:
                # Si es JSONL
                for line in content.splitlines():
                    try:
                        entry = json.loads(line)
                        msg = entry.get("message", "")
                        match = pattern.search(msg)
                        if match:
                            asic = match.group(1)
                            core = f"{match.group(2)}/{match.group(3)}"
                            asic_counts[asic] += 1
                            core_counts[core] += 1
                            total_shares += 1
                    except: pass
    except Exception as e:
        print(f"Error leyendo logs: {e}")
        return

    print(f"Shares procesados con metadatos de chip: {total_shares}")
    if total_shares > 0:
        print(f"Distribución por ASIC nr: {dict(asic_counts)}")
        # Mostrar los 5 cores más activos
        print(f"Top 5 Cores: {core_counts.most_common(5)}")
    else:
        print("⚠️ No se encontraron metadatos de 'ASIC nr' o 'Core' en los logs.")
        print("Esto significa que no podemos detectar 'Chip Fantasma' por ahora.")

def analyze_sensor_anomalies():
    print("\n=== 2. ANÁLISIS DE DATOS CRUDOS (Buscando Sensores Rotos) ===")
    if not RAW_DATA.exists():
        print("❌ No se encontró bitaxe_samples.marked.jsonl")
        return

    total = 0
    anomalies_temp = 0
    anomalies_volt = 0
    anomalies_power = 0

    with RAW_DATA.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            try:
                d = json.loads(line)
                total += 1
                hr = d.get("hashRate", 0)
                
                # Si hay hashrate, pero los sensores marcan 0
                if hr > 0:
                    if d.get("temp", 0) == 0 or d.get("temp") is None:
                        anomalies_temp += 1
                    if d.get("voltage", 0) == 0 or d.get("voltage") is None:
                        anomalies_volt += 1
                    if d.get("power", 0) == 0 or d.get("power") is None:
                        anomalies_power += 1
            except:
                pass

    print(f"Total muestras analizadas: {total:,}")
    print(f"Anomalías de Temperatura (temp=0 con hashrate > 0): {anomalies_temp} ({anomalies_temp/max(total,1)*100:.3f}%)")
    print(f"Anomalías de Voltaje (voltage=0 con hashrate > 0): {anomalies_volt} ({anomalies_volt/max(total,1)*100:.3f}%)")
    print(f"Anomalías de Potencia (power=0 con hashrate > 0): {anomalies_power} ({anomalies_power/max(total,1)*100:.3f}%)")
    
    if anomalies_temp + anomalies_volt + anomalies_power > 0:
        print("✅ ¡Hay anomalías detectables! El MLP V4 (Guardián) tiene trabajo que hacer.")
    else:
        print("⚠️ Los datos están muy limpios. Podríamos necesitar buscar anomalías más sutiles (ej. saltos bruscos).")

if __name__ == "__main__":
    print("🔍 DIAGNÓSTICO DE DATOS PARA EL MLP LITE V4\n")
    analyze_asic_logs()
    analyze_sensor_anomalies()
    print("\n✅ Diagnóstico completado.")
