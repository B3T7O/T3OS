#!/usr/bin/env python3
import subprocess
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUST_BIN = ROOT / "rust_mlkem" / "target" / "release" / "rust_mlkem"

def generar_llaves_y_probar():
    print("🚀 Llamando al motor de Rust (ML-KEM 1024)...")
    try:
        result = subprocess.run([str(RUST_BIN)], capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        
        if data.get("success"):
            print("✅ Criptografía Post-Cuántica validada exitosamente.")
            print(f"🔑 Secreto compartido: {data['shared_secret_alice'][:16]}... (truncado por seguridad)")
            print(f"📏 Longitud del ciphertext: {len(data['ciphertext'])} caracteres hex")
            return data
        else:
            print("❌ Error: Los secretos de Alice y Bob no coinciden.")
            return None
            
    except FileNotFoundError:
        print(f"❌ No se encontró el binario en {RUST_BIN}. Compilalo con 'cargo build --release'.")
    except Exception as e:
        print(f"❌ Error ejecutando Rust: {e}")

if __name__ == "__main__":
    generar_llaves_y_probar()
