#!/usr/bin/env python3
"""Agente Auditor — no opina: recalcula. Todo veredicto lleva números.
Un artefacto sin número chequeable = 'no verificable' (fallo, no opinión)."""
import json, math
from pathlib import Path

PERFIL = json.loads((Path(__file__).parent / "perfil.json").read_text())

def verificar_pi(afirmacion_valor, terminos_afirmados):
    """Recalcula π con la serie de Ramanujan y compara con lo afirmado."""
    import mpmath as mp
    mp.mp.dps = 30
    c = 9801 / (2 * mp.sqrt(2))   # constante Ramanujan
    s = sum((mp.factorial(4*k)*(1103+26390*k))/((mp.factorial(k)**4)*(396**(4*k)))
            for k in range(terminos_afirmados))
    pi_calc = float(c / s)
    return {"afirmado": afirmacion_valor, "recalculado": pi_calc,
            "delta": abs(afirmacion_valor - pi_calc),
            "veredicto": "HONESTO" if abs(afirmacion_valor - pi_calc) < 1e-9 else "FALSO"}

def verificar_mae(mae_afirmado, serie, prediccion):
    """Recalcula el MAE de una predicción contra la serie real."""
    mae_real = sum(abs(a-b) for a, b in zip(serie, prediccion)) / len(prediccion)
    return {"mae_afirmado": mae_afirmado, "mae_recalculado": round(mae_real, 6),
            "veredicto": "HONESTO" if abs(mae_afirmado - mae_real) < 1e-3 else "FALSO"}

def verificar_dato_falso(valor, campo):
    """Regla de la casa: ¿es un 0 falso disfrazado de dato?"""
    if valor in (0, 0.0, "0") and campo not in ("racha_actual",):
        return {"campo": campo, "valor": valor, "veredicto": "SOSPECHOSO (¿0 falso?)"}
    return {"campo": campo, "valor": valor, "veredicto": "OK"}

def estudiar():
    # Auto-examen: el auditor verifica una afirmación verdadera y una falsa
    pi_ok = verificar_pi(math.pi, 3)          # afirmación verdadera
    pi_falso = verificar_pi(3.15, 3)          # afirmación falsa plantada
    return {"agente": "auditor", "filosofia": PERFIL["filosofia"],
            "test_honesto": pi_ok, "test_falso": pi_falso,
            "capacidad_demostrada": pi_ok["veredicto"]=="HONESTO" and pi_falso["veredicto"]=="FALSO"}

if __name__ == "__main__":
    print(json.dumps(estudiar(), indent=2, ensure_ascii=False))
