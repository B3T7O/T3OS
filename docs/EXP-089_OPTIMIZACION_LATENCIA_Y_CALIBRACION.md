# EXP-089: Optimización de Latencia y Calibración de Hardware

**Fecha:** 2026-12-07
**Estado:** Completado

## 1. Resolución de Latencia (El fin del Proxy)
- **Problema:** El `lite_proxy.py` en Python agregaba 150ms de overhead.
- **Solución:** Se bypasseó el proxy y el Bitaxe se conectó directo a `solo.ckpool.org`.
- **Resultado:** Latencia bajó de ~200ms a **45ms**. Hashrate estable.

## 2. Desbloqueo del AI Bridge
- **Problema:** Un `return` incondicional en `core/ai_bridge.py` (línea 435) mataba el flujo antes de consultar a Inkling2.
- **Solución:** Se eliminó el `return` huérfano. Se arregló el cooldown (leía `bridge_decisions.jsonl` en vez de `last_freq_change.txt`).
- **Resultado:** La IA volvió a decidir y subió la frecuencia de 590 a 600 MHz.

## 3. Revivir Colibrí
- **Problema:** `pulse_series.py` no tenía timer y el archivo tenía un hueco de 6 días, causando falsas anomalías.
- **Solución:** Se reconstruyó el archivo con 256 bloques continuos y se creó el timer `teos-pulse-series.timer` (cada 10 min).
- **Resultado:** `truth_score: 0.89`, `cv: 0.9561` (RESONANCIA_ESTABLE).

## 4. Calibración de Hardware (Machine Learning)
- Se analizaron 37 MB de telemetría (`bitaxe_samples.marked.jsonl`).
- **Hallazgo:** 595 MHz es el punto dulce (error 0.78%, temp 48°C). 600 MHz sube el error a 1.31% y la temp a 53°C.
- **Acción futura:** Ajustar la función de recompensa del Bridge para preferir 595 MHz.

## 5. Backlog (Futuro)
- **Camino B (Proxy Invisible):** Usar `socat` o `nftables` para interceptar Stratum sin lag de Python. No es urgente, la API HTTP del Bitaxe es suficiente por ahora.
