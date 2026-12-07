#!/usr/bin/env python3
"""
TEOS v2 Integration Module
Funciones auxiliares para integrar Inkling 2 + Maxwell en ai_bridge.py
"""
import sys
import json
import urllib.request
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE

def maxwell_thermal_guard(freq, temp, vr_temp, ambient_temp=25.0):
    """
    Guardia de Maxwell Calibrada: Basada en umbrales reales observados.
    Tu hardware es muy estable. Los límites de peligro son:
    - Temp ASIC > 53.5°C (95% del tiempo está < 52.9°C)
    - Temp VRM > 66.5°C (95% del tiempo está < 66.0°C)
    """
    try:
        # Umbrales calibrados con margen de seguridad de 0.5°C
        MAX_SAFE_TEMP = 53.5
        MAX_SAFE_VRM = 66.5
        
        if temp > MAX_SAFE_TEMP or vr_temp > MAX_SAFE_VRM:
            return False # ¡Peligro! Superar los límites observados estables.
        return True
    except Exception as e:
        print(f"⚠️ Maxwell Guard error: {e}")
        return True # Fallback seguro

def get_inkling2_decision():
    """
    Obtiene el estado del hardware internamente y consulta a Inkling 2.
    Si falla, retorna None para que ai_bridge.py use su lógica original.
    """
    try:
        BITAXE_URL = "http://192.168.18.45/api/system/info"
        with urllib.request.urlopen(BITAXE_URL, timeout=2) as r:
            d = json.loads(r.read())
            
        current_freq = d.get("frequency", 590)
        temp = d.get("temp", 50.0)
        vr_temp = d.get("vrTemp", 55.0)
        err = d.get("errorPercentage", 0.0)
        
        sys.path.insert(0, str(BASE / "tools"))
        from inkling2_looped_reasoning import Inkling2LoopedReasoning
        
        reasoner = Inkling2LoopedReasoning(max_iterations=5, timeout_seconds=2.0)
        decision, confidence = reasoner.reason(current_freq, temp, vr_temp, err)
        print(f"🔍 INKLING2 RAW: decision={decision} conf={confidence} freq={current_freq} temp={temp} vr_temp={vr_temp} err={err}")
        
        if decision == "INCREASE":
            if not maxwell_thermal_guard(current_freq + 5, temp, vr_temp):
                print("⚠️ Maxwell Guard: Aumento bloqueado por límites térmicos físicos.")
                decision = "HOLD"
        
        return decision, confidence
    except Exception as e:
        print(f"⚠️ Inkling 2 falló (fallback a lógica clásica): {e}")
        return None, 0.0
