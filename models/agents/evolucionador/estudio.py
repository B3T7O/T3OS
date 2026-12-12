#!/usr/bin/env python3
"""Agente Evolucionador — encarnación Colibrí: optimiza GH/W con resonancia
(penaliza varianza). Inkling2: propone solo con confianza; si no converge, 'no sé'."""
import json, statistics
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent.parent
PERFIL = json.loads((Path(__file__).parent / "perfil.json").read_text())

def cargar_serie(path, campo):
    p = ROOT / path
    if not p.exists(): return None
    vals = []
    for l in p.read_text().splitlines():
        try:
            v = json.loads(l).get(campo)
            if isinstance(v, (int, float)): vals.append(float(v))
        except Exception: continue
    return vals if len(vals) >= 100 else None

def resonancia(serie):
    """Colibrí: CV bajo = resonancia estable."""
    m = statistics.mean(serie)
    return {"media": round(m, 4), "cv": round(statistics.stdev(serie)/m, 4) if m else None}

def estudiar():
    r = {"agente": "evolucionador", "filosofia": PERFIL["filosofia"]}
    temp = cargar_serie("gym/state/twin_feed.jsonl", "temp")
    power = cargar_serie("gym/state/twin_feed.jsonl", "power")
    if temp: r["resonancia_temp"] = resonancia(temp)
    if power: r["resonancia_power"] = resonancia(power)
    # Inkling2: correlación temp-power con confianza según n
    if temp and power and len(temp) == len(power):
        corr = float(np.corrcoef(temp, power)[0,1])
        r["correlacion_temp_power"] = {"valor": round(corr, 4),
            "confianza": round(min(1.0, len(temp)/1000), 3),
            "lectura": "power sube → temp sube (esperado)" if corr > 0.5 else "relación débil"}
    return r

if __name__ == "__main__":
    print(json.dumps(estudiar(), indent=2, ensure_ascii=False))
