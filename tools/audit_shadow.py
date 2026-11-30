#!/usr/bin/env python3
"""
EXP-070: Auditoría del Gemelo Digital (Shadow Evaluator)
Compara las predicciones del MLP con la realidad subsecuente.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
# Revisamos tanto el V1 como el V2 (si acaba de arrancar, V2 estará vacío)
FILES = [
    BASE / "data/processed/shadow_evaluation_v2.jsonl",
    BASE / "data/processed/shadow_evaluation.jsonl"
]

def analyze_file(filepath):
    if not filepath.exists():
        return None
    
    lines = []
    with filepath.open("r") as f:
        for line in f:
            try:
                lines.append(json.loads(line))
            except: pass
            
    if len(lines) < 2:
        return {"file": filepath.name, "status": "Muy pocos datos (acumulando)"}

    tp = fp = fn = tn = 0
    correct_preds = 0
    total_preds = 0

    # Recorremos emparejando la predicción (i) con la realidad 5 min después (i+1)
    for i in range(len(lines) - 1):
        pred = lines[i].get("prob_v4", 0.0)
        real_err_next = lines[i+1].get("err", 0.0)
        
        # El sistema considera "peligro" si la predicción > 70% (umbral del AI Bridge)
        predicted_danger = 1 if pred > 0.70 else 0
        actual_danger = 1 if real_err_next > 1.0 else 0
        
        if predicted_danger == 1 and actual_danger == 1: tp += 1
        elif predicted_danger == 1 and actual_danger == 0: fp += 1
        elif predicted_danger == 0 and actual_danger == 1: fn += 1
        elif predicted_danger == 0 and actual_danger == 0: tn += 1
        
        total_preds += 1

    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-10)
    acc = (tp + tn) / max(total_preds, 1)

    return {
        "file": filepath.name,
        "muestras": len(lines),
        "falsas_alarmas": fp,
        "peligros_reales": tp,
        "peligros_no_vistos": fn,
        "calma_correcta": tn,
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "accuracy": acc
    }

def main():
    print("=== 🕵️‍♂️ AUDITORÍA DEL GEMELO DIGITAL ===")
    
    for f in FILES:
        res = analyze_file(f)
        if not res: continue
        
        print(f"\n📄 Archivo: {res['file']}")
        if "status" in res:
            print(f"   ⏳ {res['status']}")
            continue
            
        print(f"   Muestras totales: {res['muestras']}")
        print(f"   ✅ Calma correcta (TN):       {res['calma_correcta']}")
        print(f"   🚨 Peligros reales vistos:    {res['peligros_reales']} (TP)")
        print(f"   ❌ Falsas alarmas (FP):       {res['falsas_alarmas']}")
        print(f"   ❌ Peligros no vistos (FN):   {res['peligros_no_vistos']}")
        
        print(f"   ----------------------------------")
        print(f"   🎯 Precisión: {res['precision']*100:.1f}% (Cuando dijo peligro, ¿era verdad?)")
        print(f"   🎯 Recall:    {res['recall']*100:.1f}% (De los peligros, ¿cuántos atrapó?)")
        print(f"   🏆 F1-Score:  {res['f1']:.3f}")
        
        if res['falsas_alarmas'] > res['peligros_reales']:
            print("   ⚠️  VEREDICTO: Sigue siendo un poco paranoico. Da muchas falsas alarmas.")
        elif res['peligros_no_vistos'] > 0 and res['peligros_reales'] > 0:
            print("   ⚠️  VEREDICTO: Se le escapan algunos peligros, pero está equilibrado.")
        elif res['f1'] > 0.5:
            print("   ✅ VEREDICTO: ¡El Gemelo está aprendiendo y afinando bien!")
        else:
            print("   🟡 VEREDICTO: Acumulando datos, pero el hardware está tan estable que no hay peligros que aprender.")

if __name__ == "__main__":
    main()
