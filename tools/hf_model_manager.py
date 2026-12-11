#!/usr/bin/env python3
"""
🔍 T3OS HF Scout v1.1 — El Reclutador (censo: solo BUSCA, no descarga)
Inmune a versiones: prueba varios dialectos de list_models y ordena localmente.
Misión: predecir desviaciones de error/temp (la banda huérfana).
"""
from huggingface_hub import HfApi

MAX_SIZE_MB = 100
MISIONES = [
    ("time-series-forecasting", "predicción de series (error/temp)"),
    ("tabular-regression",      "regresión tabular (features del Bitaxe)"),
]

def buscar(api, tag, limit=15):
    """Prueba dialectos de list_models del más completo al más mínimo."""
    for kwargs in (
        {"pipeline_tag": tag, "sort": "downloads", "direction": -1, "limit": limit},
        {"pipeline_tag": tag, "sort": "downloads", "limit": limit},
        {"pipeline_tag": tag, "limit": limit},
        {"pipeline_tag": tag},
    ):
        try:
            return list(api.list_models(**kwargs))
        except TypeError:
            continue
        except Exception as e:
            print(f"  ❌ error de red/API: {e}")
            return []
    return []

def size_mb(m):
    try:
        sizes = []
        for s in (m.siblings or []):
            v = getattr(s, "size", None)
            if v is None and isinstance(s, dict):
                v = s.get("size")
            if v:
                sizes.append(v)
        return max(sizes) / 1e6 if sizes else None
    except Exception:
        return None

def main():
    api = HfApi()
    for tag, desc in MISIONES:
        print(f"\n═══ MISIÓN: {desc} ═══")
        models = buscar(api, tag)
        if not models:
            print("  (sin resultados o búsqueda falló)"); continue
        # orden local por descargas (independiente de la API)
        models.sort(key=lambda m: m.downloads or 0, reverse=True)
        for m in models[:15]:
            mb = size_mb(m)
            safe = "✅" if mb and mb <= MAX_SIZE_MB else "⛔"
            size_s = f"{mb:.0f}MB" if mb else "?"
            print(f"  {safe} {m.id:55s} {size_s:>8}  ↓{m.downloads or 0}")

if __name__ == "__main__":
    main()
