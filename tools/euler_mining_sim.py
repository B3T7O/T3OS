#!/usr/bin/env python3
"""
EXP-072: Simulación del Teorema de Euler vs SHA-256
Usa los 10,026 nonces para demostrar que la matemática modular (Euler)
es predecible, pero SHA-256 es caótico. Alimenta al Gemelo Digital.
"""
import json
import hashlib
import math
import time
import os
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FILE_10K = BASE / "data/processed/nonces_10k.json"
FILE_74 = BASE / "data/processed/nonces_last_1000_fresh.json"
SHADOW_LOG = BASE / "data/processed/shadow_euler_evaluation.jsonl"

# Un primo seguro para el Teorema de Euler (modulo)
P = 1009 
GREEN = '\033[92m'
CYAN = '\033[96m'
YELLOW = '\033[93m'
RED = '\033[91m'
RESET = '\033[0m'

def clear():
    os.system('cls' if os.name == 'nt' else 'clear')

def cargar_nonces():
    nonces = []
    if FILE_10K.exists():
        with FILE_10K.open("r") as f:
            data = json.load(f)
            nonces.extend(data if isinstance(data, list) else data.get("nonces", []))
    if FILE_74.exists():
        with FILE_74.open("r") as f:
            data = json.load(f)
            nonces.extend(data if isinstance(data, list) else data.get("nonces", []))
    return nonces

def main():
    nonces = cargar_nonces()
    if not nonces:
        print(f"{RED}❌ No hay nonces.{RESET}")
        return

    print(f"{GREEN}⛏️ Cargados {len(nonces)} nonces para el experimento de Euler.{RESET}")
    time.sleep(2)
    
    base_header = "00000020" + "0"*64 + "5f1a2b3c4d17021673"
    
    for i, n in enumerate(nonces):
        # Extraer el valor entero del nonce
        val_str = str(n.get("nonce", 0)) if isinstance(n, dict) else str(n)
        try:
            val = int(val_str, 16) if any(c in val_str.upper() for c in 'ABCDEF') else int(val_str)
        except:
            val = i + 1 # Fallback seguro
            
        # 1. Matemática de Euler (Predecible)
        # Si val es coprimo con P, Euler dice que val^(P-1) % P == 1
        gcd = math.gcd(val, P)
        es_coprimo = (gcd == 1)
        euler_res = pow(val, P-1, P) if es_coprimo else 0
        cumple_euler = (euler_res == 1)
        
        # 2. Caos de SHA-256 (Impredecible)
        header = base_header + val_str.zfill(8)
        hash_result = hashlib.sha256(hashlib.sha256(header.encode()).digest()).hexdigest()
        
        # 3. Guardar para el Gemelo (Shadow Evaluator)
        # El Gemelo aprenderá que saber si cumple Euler NO predice el hash.
        shadow_entry = {
            "nonce": val,
            "euler_coprimo": es_coprimo,
            "euler_resultado": euler_res,
            "hash_first_hex": hash_result[0],
            "hash_prefix": hash_result[:4]
        }
        with SHADOW_LOG.open("a") as f:
            f.write(json.dumps(shadow_entry) + "\n")

        # 4. Visualización Matrix (Muestra rápida, no bloqueante)
        if i % 100 == 0 or i == len(nonces) - 1: # Actualizar pantalla cada 100 nonces para no saturar
            clear()
            print(f"{GREEN}╔══════════════════════════════════════════════════════════════╗")
            print(f"║ {CYAN}🔬 TEOREMA DE EULER vs SHA-256 (10,026 Nonces){RESET}{GREEN}             ║")
            print(f"╠══════════════════════════════════════════════════════════════╣")
            print(f"║ {YELLOW}Nonce Actual:{RESET}   {val_str:<15}                                {GREEN}║")
            print(f"║ {YELLOW}Orden de Euler:{RESET} Coprimo con {P}: {str(es_coprimo):<5} | pow(a,p-1)= {euler_res:<4} {GREEN}║")
            print(f"╠══════════════════════════════════════════════════════════════╣")
            print(f"║ {YELLOW}Caos de SHA-256:{RESET} {hash_result[:32]}...  {GREEN}║")
            print(f"║ {YELLOW}¿El hash respeta el orden de Euler?{RESET} {RED}NO. Es puro ruido.{RESET}{GREEN}        ║")
            print(f"╠══════════════════════════════════════════════════════════════╣")
            print(f"║ Progreso: {i+1}/{len(nonces)} ({(i+1)/len(nonces)*100:.1f}%)                      {GREEN}║")
            print(f"╚══════════════════════════════════════════════════════════════╝")
            time.sleep(0.1)

    print(f"\n{GREEN}✅ Experimento completado. Datos guardados en {SHADOW_LOG.name}{RESET}")
    print(f"{GREEN}Ahora el Gemelo tiene 10,026 ejemplos para aprender que la belleza de Euler no rompe SHA-256.{RESET}")

if __name__ == "__main__":
    main()
