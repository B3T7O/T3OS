#!/usr/bin/env python3
"""Agente Matemático — encarnación Inkling2: itera términos hasta convergencia,
declara confianza; si no converge, 'no sé'. Regla de la casa: nada falso."""
import mpmath as mp
import math, json
from pathlib import Path

PERFIL = json.loads((Path(__file__).parent / "perfil.json").read_text())
CONFIANZA_UMBRAL = 0.7

def ramanujan_pi(n_terminos, tol=1e-12):
    """Serie de Ramanujan para 1/π (1914): cada término añade ~8 dígitos.
    Inkling2: itera creencias (sumas parciales) hasta convergencia."""
    mp.mp.dps = 50
    c = 9801 / (2 * mp.sqrt(2))   # constante de la serie de Ramanujan (1/π = (2√2/9801)·Σ)
    suma, creencias = mp.mpf(0), []
    for k in range(n_terminos):
        suma += (mp.factorial(4*k) * (1103 + 26390*k)) / \
                ((mp.factorial(k)**4) * (396**(4*k)))
        creencias.append(float(c / suma))
        if len(creencias) >= 2 and abs(creencias[-1] - creencias[-2]) < tol:
            delta = abs(creencias[-1] - creencias[-2])
            conf = 1.0 if delta == 0 else min(1.0, max(0.0, -math.log10(delta) / 12))
            return {"valor": creencias[-1], "terminos": k+1,
                    "error_vs_pi": abs(creencias[-1] - math.pi),
                    "convergio": True, "confianza": round(conf, 3)}
    return {"valor": creencias[-1] if creencias else None, "terminos": n_terminos,
            "convergio": False, "confianza": 0.0,
            "respuesta": "no sé (la serie no convergió en los términos dados)"}

def logaritmo_dificultad(bits):
    """Bitcoin: target = 2^(256-bits) → probabilidad de hash válido = 1/target.
    El logaritmo ES la dificultad: log2(target) = 256 - bits."""
    target = 2 ** (256 - bits)
    return {"bits": bits, "log2_target": 256 - bits,
            "prob_por_hash": 1.0 / target,
            "hashes_esperados_por_bloque": target}

def integral_spiridonov_demo(a=1.0, b=2.0):
    """Homenaje a Spiridonov: integral hipergeométrica evaluada numéricamente.
    (La integral cerrada de Spiridonov es de Q-binodales; aquí demostramos
    el método: integración numérica con convergencia declarada.)"""
    f = lambda x: x**a * mp.e**(-x)          # gamma-like: base del modelo
    val = mp.quad(f, [0, mp.inf])
    return {"integral": float(val), "esperado_gamma": float(mp.gamma(a+1)),
            "convergio": abs(val - mp.gamma(a+1)) < 1e-8}

def estudiar():
    r = {"agente": "matematico", "filosofia": PERFIL["filosofia"]}
    r["ramanujan_pi"] = ramanujan_pi(5)
    r["logaritmo_dificultad"] = logaritmo_dificultad(32)   # dificultad típica de pool
    r["integral_demo"] = integral_spiridonov_demo()
    return r

if __name__ == "__main__":
    print(json.dumps(estudiar(), indent=2, ensure_ascii=False, default=str))
