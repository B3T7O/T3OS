# EXP-088: Simulación de Chip Cuántico y Modelo de Extrapolación de Riesgo

**Fecha:** 2026-12-05  
**Rama:** `feat/exp086-gemelo-gym`  
**Estado:** Implementado y Validado

## 🎯 Objetivo
Implementar un simulador del algoritmo de Shor (Shor-lite) y un modelo matemático de extrapolación de recursos para evaluar la amenaza cuántica sobre ECDSA secp256k1 (Bitcoin). Esta métrica se integra en el ciclo de decisión prospectiva de T3OS (AI Bridge + Colibri) para aplicar principios de equilibrio de Nash ante amenazas futuras ("Harvest Now, Decrypt Later").

## 🛠️ Implementación
1. **`gym/quantum_chip_sim.py`**: 
   - Simulador clásico del algoritmo de Shor para factorización de enteros pequeños (15, 21, 35, 77, 91, 143, 221).
   - Función `get_ecdsa_quantum_extrapolation()`: Calcula qubits lógicos necesarios (~2304), puertas T (~1.2e9), y estima el horizonte de amenaza (~35.4 años desde 2026), generando un `quantum_risk_score` normalizado (0.0 a 1.0).
2. **`gym/loop_main.py`**: Carga dinámica (`_load_mod`) y ejecución de la suite cuántica en cada ciclo del gimnasio, inyectando el score en el estado del bot sin bloquear el flujo principal.
3. **`core/ai_bridge.py`**: Inyección del `quantum_risk_score` en el diccionario de decisiones prospectivas.
4. **`gym/quantum_colibri_router_v4.py`**: Lógica de defensa prospectiva (Equilibrio de Nash). Si `quantum_risk_score > 0.4`, activa `strategy_override = 'defensive_pq_ready'` y eleva `min_confidence` a 0.95, priorizando la estabilidad sobre la agresividad.

## 📊 Resultados de Validación
- **Factorización**: 7/7 objetivos factorizados exitosamente en <0.3ms.
- **Extrapolación Realista**: 
  - Qubits lógicos requeridos: 2304
  - Qubits lógicos disponibles (base 2026): 5
  - Gap Factor: 460.8x
  - Horizonte estimado de amenaza: ~35.4 años
  - `quantum_risk_score` actual: **0.1152** (Estrategia recomendada: `"monitor"`)

## 🔒 Notas de Seguridad y Arquitectura
- El entorno de dependencias cuánticas se aísla en `.venv_quantum/` (excluido de Git vía `.gitignore`).
- El sistema no intenta romper criptografía real; simula la arquitectura y extrapola el riesgo para la toma de decisiones prospectivas, alineándose con la preparación para criptografía post-cuántica (ML-KEM/retículos).
