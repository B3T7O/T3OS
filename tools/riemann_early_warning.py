#!/usr/bin/env python3
"""
Análisis Espectral (Riemann/Euler): Alerta Temprana de Caos
Detecta inestabilidad espectral ANTES de que el Watchdog dispare.
"""
import numpy as np
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LOG_PATH = BASE / "logs" / "overclock_watchdog.log"

def check_spectral_anomaly(window_size=100):
    print("🌀 Análisis Espectral (Riemann/Euler): Iniciando...")
    
    if not LOG_PATH.exists():
        print(f"⚠️ Log del Watchdog no encontrado en {LOG_PATH}")
        return False
        
    recent_errors = []
    with open(LOG_PATH, 'r') as f:
        lines = f.readlines()[-window_size:]
        for line in lines:
            try:
                # Busca "Err_win=1.43%" o similar en el log
                err_str = line.split("Err_win=")[1].split("%")[0]
                recent_errors.append(float(err_str))
            except (IndexError, ValueError):
                continue
                
    if len(recent_errors) < 20:
        print(f"⚠️ No hay suficientes datos en el log ({len(recent_errors)} registros). Se necesitan al menos 20.")
        return False
        
    errors = np.array(recent_errors)
    
    # Aplicar FFT (Matemáticas de Euler/Fourier)
    fft_values = np.fft.fft(errors)
    fft_frequencies = np.fft.fftfreq(len(errors))
    
    # Calcular la potencia en altas frecuencias (indicador de caos/inestabilidad)
    high_freq_mask = np.abs(fft_frequencies) > 0.1
    high_freq_power = np.sum(np.abs(fft_values[high_freq_mask])**2)
    total_power = np.sum(np.abs(fft_values)**2) + 1e-9
    
    chaos_ratio = high_freq_power / total_power
    
    print(f"   Muestras analizadas: {len(recent_errors)}")
    print(f"   Potencia de Caos (Alta Frecuencia): {chaos_ratio:.4f}")
    
    # Umbral de advertencia temprana
    if chaos_ratio > 0.35:
        print("   ⚠️ ¡ALERTA ESPECTRAL! Inestabilidad detectada ANTES del fallo crítico.")
        print("   👉 Recomendación: Bajar frecuencia preventivamente 15 MHz.")
        return True
    else:
        print("   ✅ Espectro estable. Hardware en régimen ordenado.")
        return False

if __name__ == "__main__":
    check_spectral_anomaly()
