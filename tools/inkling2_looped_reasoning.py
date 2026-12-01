#!/usr/bin/env python3
"""
Filosofía Inkling 2: Razonamiento en Bucle con CIERRE FORZOSO
Garantiza que SIEMPRE termina, incluso si no converge.
"""
import numpy as np
import json
import os
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

class Inkling2LoopedReasoning:
    def __init__(self, max_iterations=5, timeout_seconds=2.0):
        self.max_iterations = max_iterations
        self.timeout_seconds = timeout_seconds
        
    def reason(self, current_freq, temp, vr_temp, err, target_err=0.5):
        start_time = time.time()
        print(f"🔄 Inkling 2: Iniciando razonamiento en bucle...")
        print(f"   Máximo {self.max_iterations} iteraciones O {self.timeout_seconds}s (lo que ocurra primero)")
        
        # Cargar ley física descubierta por Feynman (si existe)
        feynman_law = None
        law_path = BASE / "data" / "processed" / "feynman_discovered_law.json"
        if law_path.exists():
            try:
                with open(law_path, 'r') as f:
                    feynman_law = json.load(f)
            except Exception as e:
                print(f"   ⚠️ Error cargando ley de Feynman: {e}")

        belief = 0.5  # Creencia inicial neutral
        previous_belief = 0.0
        converged = False
        iterations_used = 0
        
        for iteration in range(1, self.max_iterations + 1):
            # CIERRE POR TIEMPO
            elapsed = time.time() - start_time
            if elapsed > self.timeout_seconds:
                print(f"   ⏱️ TIMEOUT: {elapsed:.2f}s > {self.timeout_seconds}s. Cerrando bucle forzosamente.")
                break
            
            iterations_used = iteration
            
            # 1. Observar el contexto (normalizado a 0-1)
            thermal_stress = max(0.0, min(1.0, (temp - 50.0) / 4.0))  # Calibrado: 50°C=0, 54°C=1
            vrm_stress = max(0.0, min(1.0, (vr_temp - 60.0) / 7.0))   # Calibrado: 60°C=0, 67°C=1
            error_stress = max(0.0, min(1.0, err / (target_err * 2.0)))
            
            # 2. Aplicar ley física de Feynman (si existe)
            feynman_penalty = 0.0
            if feynman_law:
                try:
                    coeffs = feynman_law.get("coeffs", [0, 0])
                    predicted_err = np.polyval(coeffs, temp)
                    # Si el error real supera significativamente al predicho por la física, penalizar
                    if err > predicted_err * 1.5:
                        feynman_penalty = 0.3
                except Exception:
                    pass
            
            # 3. Actualizar creencia (fusión de evidencias)
            new_belief = (
                0.35 * thermal_stress +
                0.35 * vrm_stress +
                0.20 * error_stress +
                0.10 * feynman_penalty
            )
            
            # Suavizar con creencia anterior (evita oscilaciones bruscas)
            belief = 0.7 * new_belief + 0.3 * belief
            
            print(f"   Iteración {iteration}: Creencia = {belief:.4f} (Δ = {abs(belief - previous_belief):.4f})")
            
            # 4. Verificar convergencia
            if abs(belief - previous_belief) < 0.02:
                print(f"   ✅ Convergencia alcanzada en iteración {iteration}")
                converged = True
                break
                
            previous_belief = belief
        
        if not converged:
            print(f"   ⚠️ No convergió, pero cerrando bucle con creencia actual: {belief:.4f}")
        
        # 5. Tomar decisión final (SIEMPRE toma una decisión)
        if belief > 0.65:
            decision = "REDUCE"
        elif belief < 0.25 and err < target_err:
            decision = "INCREASE"
        else:
            decision = "HOLD"
            
        confidence = abs(belief - 0.5) * 2  # 0 = indeciso, 1 = muy seguro
        elapsed_total = time.time() - start_time
        
        print(f"\n🎯 Decisión final: {decision}")
        print(f"   Confianza: {confidence:.2%}")
        print(f"   Iteraciones usadas: {iterations_used}/{self.max_iterations}")
        print(f"   Tiempo total: {elapsed_total:.3f}s")
        print(f"   Estado: {'✅ Convergió' if converged else '⚠️ Cerrado forzosamente'}")
        
        return decision, round(confidence, 3)

# Prueba con datos reales de tu sistema
if __name__ == "__main__":
    reasoner = Inkling2LoopedReasoning(max_iterations=5, timeout_seconds=2.0)
    
    # Datos simulados basados en tu auditoría actual
    current_freq = 590
    temp = 52.75
    vr_temp = 65.0
    err = 0.36
    
    print(f"📊 Contexto de prueba: Freq={current_freq}MHz, Temp={temp}°C, VRM={vr_temp}°C, Err={err}%\n")
    decision, confidence = reasoner.reason(current_freq, temp, vr_temp, err)
