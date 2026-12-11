#!/usr/bin/env python3
"""
🔍 T3OS HF Scout v1 — El Reclutador (modo censo: solo BUSCA, no descarga)
Busca candidatos en Hugging Face para la misión: predecir desviaciones
de error/temperatura (la banda huérfana). Filtros: pequeño + seguro.
"""
from huggingface_hub import HfApi

MAX_SIZE_MB = 100
MISIONES = [
    ("time-series-forecasting", "predicción de series (error/temp)"),
    ("tabular-regression",      "regresión tabular (features del Bitaxe)"),
]

def size_mb(info):
    try:
        return max((s.size or 0) for s in (info.siblings or [])) / 1e6
    except Exception:
        return None

def main():
    api = HfApi()
    for task, desc in MISIONES:
        print(f"\n═══ MISIÓN: {desc} (task={task}) ═══")
        try:
            models = list(api.list_models(pipeline_tag=task, sort="downloads",
                                          direction=-1, limit=15))
        except Exception as e:
            print(f"  ❌ búsqueda falló: {e}"); continue
        for m in models:
            mb = size_mb(m)
            safe = "✅" if mb and mb <= MAX_SIZE_MB else "⛔"
            size_s = f"{mb:.0f}MB" if mb else "?"
            print(f"  {safe} {m.id:55s} {size_s:>8}  ↓{m.downloads or 0}")

if __name__ == "__main__":
    main()
