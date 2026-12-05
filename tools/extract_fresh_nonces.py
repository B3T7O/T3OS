#!/usr/bin/env python3
"""
Extrae los últimos 1,000 nonces reales directamente de los logs más recientes
de AxeOS (data/processed/axeos_logs.json).
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
LOG_FILE = BASE / "data/processed/axeos_logs.json"
OUTPUT_FILE = BASE / "data/processed/nonces_last_1000_fresh.json"

def extract_nonces():
    print("=== EXTRAYENDO LOS ÚLTIMOS 1,000 NONCES FRESCOS ===")
    if not LOG_FILE.exists():
        print(f"❌ No se encontró {LOG_FILE}")
        return

    # Patrón para encontrar los nonces enviados en los shares
    # En tus logs aparece algo como: "params":["bc1q...","6aff9dca00002445","1a00000000000000","6b03a846","9ba28a2d","000b6000"]
    # El nonce suele ser el 5to elemento del array (índice 4), o está en el mensaje de asic_result.
    # Vamos a buscar el patrón exacto de 8 caracteres hexadecimales al final de las tareas o en los resultados.
    
    nonces = []
    try:
        with LOG_FILE.open("r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            # Buscamos en las líneas de mining.submit (el 5to parámetro es el nonce)
            # O en las líneas de asic_result (Nonce XXXX)
            matches = re.findall(r'"([a-f0-9]{8})","[0-9a-f]{8}"\]', content)
            if not matches:
                # Si no encuentra el patrón estricto, busca en los resultados de ASIC
                matches = re.findall(r'Nonce\s+([A-Fa-f0-9]{8})', content)
                
        # Limpiar y quitar duplicados manteniendo el orden
        seen = set()
        for n in matches:
            n_clean = n.upper()
            if n_clean not in seen:
                seen.add(n_clean)
                nonces.append(n_clean)

        if not nonces:
            print("⚠️ No se encontraron nonces en el log actual. El log puede estar vacío o con formato diferente.")
            return

        # Tomar los últimos 1000
        last_1000 = nonces[-1000:]
        
        with OUTPUT_FILE.open("w") as f:
            json.dump(last_1000, f, indent=2)

        print(f"✅ Se encontraron {len(nonces)} nonces en total.")
        print(f"✅ Se guardaron los últimos {len(last_1000)} en: {OUTPUT_FILE.name}")
        
        # Mostrar una muestra
        print("\n--- Muestra de los últimos 5 nonces extraídos ---")
        for n in last_1000[-5:]:
            print(f"  {n}")

    except Exception as e:
        print(f"❌ Error extrayendo nonces: {e}")

if __name__ == "__main__":
    extract_nonces()
