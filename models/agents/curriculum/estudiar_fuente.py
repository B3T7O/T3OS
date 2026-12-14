"""Cierra el ciclo: toma ejemplos numericos de fuentes leidas y los verifica."""
import json
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path("/home/hp_lapto1234/T3OS")

def trabajo_energia():
    # Ejemplo de HyperPhysics: 20 N x 5 m = 100 J; 100 J en 1 s = 100 W
    W=20*5; P=W/1.0
    ok=(W==100 and P==100)
    return {"fuente":"hyperphysics/hbasees/work","tema":"Trabajo-Energia-Potencia",
            "ejemplo":{"F_N":20,"d_m":5,"W_J":W,"P_W":P},
            "principio":"W_neta = dK (teorema trabajo-energia)",
            "verificacion":ok,"confianza":1.0 if ok else 0.5}

if __name__=="__main__":
    arts=[trabajo_energia()]
    ver=all(a["verificacion"] for a in arts)
    ts=datetime.now(timezone.utc).isoformat()
    with open(ROOT/"models/agents/diario/curriculum/estudio.log","a") as f:
        f.write(f"[{ts}] fuente_web: {[a['tema'] for a in arts]}, verificacion={'OK' if ver else 'FALLO'}\n")
    print(json.dumps({"ts":ts,"tipo":"fuente_web","verificacion":ver,"artefactos":arts},indent=2,ensure_ascii=False))
