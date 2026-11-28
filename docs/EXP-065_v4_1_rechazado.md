# EXP-065 — Rechazo del MLP V4.1 (Calibración fallida)

**Fecha:** 2026-11-28
**Estado:** CERRADO — RECHAZADO
**Resultado:** F1 = 0.0000

## Contexto
Intentamos re-entrenar el MLP V4 con los datos más recientes (15,000 muestras) y ajustando el umbral de error (de 1.0% a 3.0% y luego a 1.5%) para hacerlo menos paranoico.

## El Problema
El hardware está tan estable (0.17% de error real) que no hay suficientes eventos de "peligro" (errores > 1.5%) para que el modelo aprenda. El modelo se rindió y predijo "calma" todo el tiempo, fallando en detectar los pocos errores reales.

## Decisión
Mantener el MLP V4 original (F1 = 0.923) en producción. Aunque es paranoico (predice ~80% de peligro constantemente), el AI Bridge (que usa un umbral del 85%) lo ignora sabiamente. El Watchdog sigue siendo la última línea de defensa.

El hardware ha alcanzado un nivel de estabilidad donde la IA predictiva ya no tiene "ruido" que aprender. Es una victoria del hardware sobre el software.
