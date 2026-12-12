#!/usr/bin/env python3
"""Contratación de los 3 agentes — incubados en la filosofía Colibrí + Inkling 2.

Colibrí: eficiencia sobre fuerza bruta; resonancia (estabilidad) como métrica de éxito.
Inkling 2: razonamiento en bucle; creencias que convergen; confianza declarada;
           si la confianza no alcanza el umbral, la respuesta honesta es "no sé".
Regla de la casa: dato faltante = motivo, nunca un 0 falso.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "models" / "agents"
AGENTS.mkdir(parents=True, exist_ok=True)

FILOSOFIA = {
    "colibri": "Eficiencia sobre fuerza bruta. Resonancia (estabilidad, CV bajo) como métrica de éxito. Gasta lo justo.",
    "inkling2": "Razonamiento en bucle: creencias que convergen por iteración. Confianza declarada en cada conclusión. Si conf < umbral: 'no sé' es la respuesta honesta.",
    "casa": "Dato faltante = motivo explícito (s/d), nunca un 0 falso. Todo veredicto con número verificable.",
}

ROLES = {
    "matematico": {
        "tema": "Ramanujan (serie infinita de π), Spiridonov (integrales), logaritmos",
        "deps": ["sympy", "mpmath"], "ram_mb": 60,
        "encarnacion": "Cada cálculo itera términos hasta que la creencia (suma parcial) converge; declara términos usados y error residual. Si no converge: 'no sé'.",
    },
    "evolucionador": {
        "tema": "Optimización de series: freq/temp/eficiencia del Gamma 602 (8235 muestras reales)",
        "deps": ["numpy", "scipy"], "ram_mb": 150,
        "encarnacion": "Optimiza GH/W con resonancia: penaliza varianza (CV alto). Propone solo cambios que su confianza respalde; si la serie no converge a una mejora, declara 'no sé'.",
    },
    "auditor": {
        "tema": "Verificación programática de honestidad: recalcular todo artefacto",
        "deps": [], "ram_mb": 30,
        "encarnacion": "No opina: recalcula. Todo veredicto lleva los números de la verificación. Un artefacto sin número chequeable = 'no verificable' (que es un fallo, no una opinión).",
    },
}

def contratar(nombre, cfg):
    d = AGENTS / nombre
    d.mkdir(exist_ok=True)
    (d / "perfil.json").write_text(json.dumps(
        {"agente": nombre, "tema": cfg["tema"], "deps": cfg["deps"],
         "ram_estimada_mb": cfg["ram_mb"], "encarnacion": cfg["encarnacion"],
         "filosofia": FILOSOFIA}, indent=2, ensure_ascii=False), encoding="utf-8")
    if cfg["deps"]:
        r = subprocess.run([str(ROOT/".venv_sandbox/bin/pip"), "install", "-q", *cfg["deps"]])
        ok = r.returncode == 0
    else:
        ok = True
    print(f"  {'✅' if ok else '❌'} {nombre} — incubado en Colibrí+Inkling2 (RAM ~{cfg['ram_mb']} MB)")
    return ok

if __name__ == "__main__":
    print("=== CONTRATACIÓN v3 — filosofía Colibrí + Inkling 2 ===")
    ok = all(contratar(n, c) for n, c in ROLES.items())
    print("\n=== PLANTILLA (nacen con la filosofía) ===")
    for n in ROLES:
        print(f"  models/agents/{n}/perfil.json")
    sys.exit(0 if ok else 1)
