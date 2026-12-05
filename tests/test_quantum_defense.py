"""EXP-088 v2: defensa cuántica Nash del AI Bridge (helper puro)."""
from core.ai_bridge import apply_quantum_defense


def test_activa_defensa_con_riesgo_alto():
    mc, conf, activa = apply_quantum_defense(5, 2.0, 0.7)
    assert activa is True
    assert mc == 4          # reduce agresividad
    assert conf == 3.0      # exige más confianza


def test_no_interviene_con_riesgo_bajo():
    assert apply_quantum_defense(5, 2.0, 0.1) == (5, 2.0, False)


def test_umbral_exacto_no_activa():
    assert apply_quantum_defense(5, 2.0, 0.4) == (5, 2.0, False)


def test_respeta_limites_de_escala():
    assert apply_quantum_defense(2, 5.0, 0.9) == (2, 5.0, True)
