#!/usr/bin/env python3
"""Analiza si el desbalance de los dominios (CV) se relaciona con el error."""
import json
from pathlib import Path

LOG = Path("data/processed/shadow_evaluation.jsonl")

def main():
    if not LOG.exists():
        print("No hay datos del Gemelo Digital aún.")
        return

    lines = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    if not lines:
        print("El log está vacío.")
        return

    print(f"=== ANÁLISIS DE DOMINIOS (Total muestras: {len(lines)}) ===")
    
    cv_with_error = []
    cv_no_error = []

    for i in range(len(lines) - 1):
        cv = lines[i].get("domains_cv", 0.0)
        next_err = lines[i+1].get("err", 0.0)
        
        if next_err > 1.0:
            cv_with_error.append(cv)
        else:
            cv_no_error.append(cv)

    avg_cv_err = sum(cv_with_error) / len(cv_with_error) if cv_with_error else 0
    avg_cv_ok = sum(cv_no_error) / len(cv_no_error) if cv_no_error else 0

    print(f"CV promedio cuando HAY error (futuro):  {avg_cv_err:.2f}%")
    print(f"CV promedio cuando NO hay error:        {avg_cv_ok:.2f}%")
    
    if avg_cv_err > avg_cv_ok + 1.0:
        print("\n🔴 HALLAZGO: Un CV alto PREDICE errores. Debemos añadir el CV al modelo V4.")
    else:
        print("\n✅ El CV es estable. No predice errores por sí solo.")

if __name__ == "__main__":
    main()
