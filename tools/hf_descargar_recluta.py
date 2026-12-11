#!/usr/bin/env python3
"""
📦 T3OS HF Scout v2 — Descarga segura del recluta
SOLO safetensors + configs. NUNCA .bin/.pt/.ckpt (pickle = riesgo).
Destino: models/recruits/ (fuera de git, como los backups).
"""
from huggingface_hub import snapshot_download
from pathlib import Path

RECLUTA = "amazon/chronos-bolt-tiny"
DESTINO = Path("models/recruits/chronos-bolt-tiny")
PERMITIDOS = ["*.safetensors", "*.json", "*.txt", "*.md"]
PROHIBIDOS = (".bin", ".pt", ".pth", ".ckpt", ".gguf")

def main():
    print(f"📦 Descargando recluta: {RECLUTA}")
    print(f"   Filtros de seguridad: {PERMITIDOS}\n")
    path = snapshot_download(RECLUTA, local_dir=str(DESTINO), allow_patterns=PERMITIDOS)
    print(f"✅ Descargado en: {path}\n")
    total = 0
    for f in sorted(DESTINO.rglob("*")):
        if f.is_file():
            sz = f.stat().st_size; total += sz
            print(f"   {sz/1e6:8.2f}MB  {f.name}")
    print(f"   ──────────────────")
    print(f"   TOTAL: {total/1e6:.1f}MB")
    malos = [f.name for f in DESTINO.rglob("*") if f.is_file() and f.suffix.lower() in PROHIBIDOS]
    print(f"\n🔒 {'⛔ ALERTA: archivos inseguros: ' + str(malos) if malos else 'Verificado: cero formatos inseguros (solo safetensors/configs)'}")

if __name__ == "__main__":
    main()
