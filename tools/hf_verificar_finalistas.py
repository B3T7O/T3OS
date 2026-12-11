#!/usr/bin/env python3
"""
🔍 T3OS HF Scout v1.2 — Inspección de finalistas
Toma los candidatos prometedores del censo y consulta su FICHA REAL:
tamaño por archivo, formato (safetensors ✅ / onnx ✅ / .bin ⛔ / gguf ⛔).
Solo inspecciona — no descarga nada.
"""
from huggingface_hub import HfApi

FINALISTAS = [
    "amazon/chronos-bolt-tiny",
    "autogluon/chronos-bolt-tiny",
    "autogluon/chronos-bolt-mini",
    "amazon/chronos-t5-tiny",
    "ibm-granite/granite-timeseries-patchtst-fm-r2",
    "google/timesfm-2.5-200m-pytorch",
    "Prior-Labs/TabPFN-v2-reg",
]
MAX_SIZE_MB = 100
BUENOS_FORMATOS = (".safetensors", ".onnx")
MALOS_FORMATOS = (".bin", ".pt", ".pth", ".ckpt", ".gguf")

def main():
    api = HfApi()
    print("═══ FICHAS REALES DE LOS FINALISTAS ═══\n")
    for mid in FINALISTAS:
        try:
            info = api.model_info(mid, files_metadata=True)
        except Exception as e:
            print(f"❌ {mid}: {e}\n"); continue
        files = [(s.rfilename, (s.size or 0)/1e6) for s in (info.siblings or [])]
        if not files:
            print(f"❓ {mid}: sin metadatos de archivos\n"); continue
        total = sum(sz for _, sz in files)
        fmts = []
        for name, _ in files:
            low = name.lower()
            if low.endswith(BUENOS_FORMATOS): fmts.append(("✅", name))
            elif low.endswith(MALOS_FORMATOS): fmts.append(("⛔", name))
        verdict = "✅ ELEGIBLE" if total <= MAX_SIZE_MB else "⛔ GRANDE"
        tiene_bueno = any(v == "✅" for v, _ in fmts)
        tiene_malo  = any(v == "⛔" for v, _ in fmts)
        extra = ""
        if tiene_bueno: extra += " | formato seguro disponible"
        if tiene_malo and not tiene_bueno: extra += " | ⚠️ SOLO formato inseguro (.bin/.pt)"
        print(f"{verdict} {mid}")
        print(f"   total: {total:.1f}MB | archivos: {len(files)}{extra}")
        for v, name in fmts[:4]:
            print(f"   {v} {name}")
        print()

if __name__ == "__main__":
    main()
