#!/usr/bin/env python3
"""
T3OS Champion Promoter — el eslabón que faltaba.
Evalúa al campeón vigente y al candidato sobre LOS MISMOS datos recientes
(misma lógica y ventana que evolve_lab) y promueve solo si el candidato gana.
Siempre respalda al campeón saliente. Nunca destruye.
"""
import json, shutil, statistics
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
OUTCOMES  = ROOT / "data/processed/learning_outcomes_v2.jsonl"
CHAMPION  = ROOT / "data/processed/evolve_champion.json"
CANDIDATE = ROOT / "data/processed/evolve_champion_candidate.json"
HISTORY   = ROOT / "data/processed/champion_history"

METHODS = ["adaptativo_neurona", "referencia_10m", "referencia_1h",
           "media_ultimas_5", "ultimo_hashrate"]
MAX_OUTCOMES = 200000          # misma ventana que evolve_lab
MIN_REL_IMPROVEMENT = 0.2      # % de mejora relativa mínima para promover

def load_data():
    by_target = {}
    with OUTCOMES.open("r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
    if len(lines) > MAX_OUTCOMES:
        lines = lines[-MAX_OUTCOMES:]
    for ln in lines:
        ln = ln.strip()
        if not ln: continue
        try: o = json.loads(ln)
        except Exception: continue
        t, m = o.get("target_timestamp"), o.get("method")
        p, a = o.get("predicted_hashRate_GHs"), o.get("actual_hashRate_GHs")
        if not t or not m or not isinstance(p,(int,float)) or not isinstance(a,(int,float)): continue
        if a <= 0: continue
        by_target.setdefault(t, {"actual": a, "preds": {}})["preds"][m] = p
    return [d for d in by_target.values() if all(m in d["preds"] for m in METHODS)]

def ape(weights, data):
    apes = []
    for row in data:
        pred = sum(weights.get(m, 0.0) * row["preds"][m] for m in METHODS)
        apes.append(abs(pred - row["actual"]) / row["actual"] * 100)
    return statistics.mean(apes)

def main():
    if not CHAMPION.exists() or not CANDIDATE.exists():
        print("❌ Faltan campeón o candidato. Nada que promover."); return
    champ = json.loads(CHAMPION.read_text())
    cand  = json.loads(CANDIDATE.read_text())
    if cand.get("timestamp","") <= champ.get("timestamp",""):
        print("ℹ️ No hay candidato más reciente que el campeón. Nada que hacer."); return

    print("📂 Cargando outcomes (mismos datos para AMBOS)...")
    data = load_data()
    if len(data) < 100:
        print(f"❌ Solo {len(data)} targets completos. Abortando."); return
    print(f"   {len(data)} targets completos evaluados para ambos\n")

    ape_champ = ape(champ["weights"], data)
    ape_cand  = ape(cand["weights"],  data)
    print(f"🏆 Campeón   ({champ.get('timestamp','?')[:10]}): APE = {ape_champ:.4f}")
    print(f"🆕 Candidato ({cand.get('timestamp','?')[:10]}): APE = {ape_cand:.4f}")

    mejora_rel = (ape_champ - ape_cand) / ape_champ * 100
    HISTORY.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if mejora_rel >= MIN_REL_IMPROVEMENT:
        print(f"\n✅ El candidato GANA por {mejora_rel:.2f}% (mínimo {MIN_REL_IMPROVEMENT}%) → promoviendo...")
        shutil.copy2(CHAMPION, HISTORY / f"evolve_champion_{ts}.json")
        shutil.copy2(CANDIDATE, CHAMPION)
        print("💾 Campeón anterior respaldado en data/processed/champion_history/")
        print("🎉 PROMOCIÓN COMPLETADA — evolve_predictor usará los pesos nuevos en su próximo ciclo.")
    else:
        print(f"\n❌ El candidato NO gana lo suficiente ({mejora_rel:+.2f}%). El campeón se queda.")
        shutil.copy2(CANDIDATE, HISTORY / f"rejected_candidate_{ts}.json")
        print("📁 Candidato rechazado archivado (no se re-evalúa eternamente).")

if __name__ == "__main__":
    main()
