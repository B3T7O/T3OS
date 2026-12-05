#!/usr/bin/env python3
"""Analiza el log del Gemelo Digital para ver si V4 acertó en la vida real."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LOG = BASE / "data/processed/shadow_evaluation.jsonl"

def main():
    print("=== ANÁLISIS DEL GEMELO DIGITAL (Noche del 27-28 Nov) ===")
    if not LOG.exists():
        print("No hay log todavía.")
        return

    lines = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    print(f"Total de predicciones analizadas: {len(lines)}\n")

    tp = fp = fn = tn = 0
    
    # Evaluamos la predicción de cada línea contra el error de la SIGUIENTE línea (5 min después)
    for i in range(len(lines) - 1):
        pred_v4 = lines[i]["prob_v4"]
        actual_err_next = lines[i+1]["err"] # El error real en el futuro
        actual_danger = 1 if actual_err_next > 1.0 else 0
        
        # El modelo considera "peligro" si la probabilidad es > 50%
        predicted_danger = 1 if pred_v4 > 0.50 else 0
        
        if predicted_danger == 1 and actual_danger == 1: tp += 1
        elif predicted_danger == 1 and actual_danger == 0: fp += 1
        elif predicted_danger == 0 and actual_danger == 1: fn += 1
        elif predicted_danger == 0 and actual_danger == 0: tn += 1

    print(f"--- MATRIZ DE CONFUSIÓN (Umbral V4 > 50%) ---")
    print(f"✅ Aciertos de peligro (TP): {tp}")
    print(f"❌ Falsas alarmas (FP):       {fp}")
    print(f"❌ Peligros no vistos (FN):   {fn}")
    print(f"✅ Aciertos de calma (TN):    {tn}")
    
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-10)
    
    print(f"\n--- RENDIMIENTO EN VIVO ---")
    print(f"Precisión: {prec*100:.1f}% (De las veces que dijo 'peligro', ¿cuántas acertó?)")
    print(f"Recall:    {rec*100:.1f}% (De los peligros reales, ¿cuántos detectó?)")
    print(f"F1-Score:  {f1:.4f}")
    
    if fp > tp:
        print("\n⚠️ HALLAZGO: El modelo está dando muchas 'falsas alarmas' (Predice peligro, pero no pasa nada). El umbral del 1% es muy sensible.")
    elif fn > 0:
        print("\n⚠️ HALLAZGO: Se le escaparon algunos errores. Podríamos necesitar un umbral más bajo.")
    else:
        print("\n✅ El modelo estuvo perfecto en la noche. No se le escapó nada.")

if __name__ == "__main__":
    main()
