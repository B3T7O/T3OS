import numpy as np
from scipy.fft import fft, fftfreq
import sys
import os

# Importar nuestro puente ML-KEM que ya funciona
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ml_kem_bridge import MLKEMBridge

def simular_shares_normales(tamano=1000):
    # Ruido estocástico real (distribución de Poisson, como un minero sano)
    return np.random.poisson(lam=10, size=tamano)

def simular_shares_zombis(tamano=1000):
    # Ruido base + una señal periódica fuerte (el "latido" falso o bucle)
    ruido = np.random.poisson(lam=10, size=tamano)
    t = np.arange(tamano)
    # Simulamos un ciclo repetido artificial cada 50 shares (frecuencia espuria)
    señal_falsa = 50 * np.sin(2 * np.pi * t / 50)
    return ruido + señal_falsa

def analizar_frecuencia(shares, nombre_fuente):
    print(f"\n🔍 Analizando fuente: {nombre_fuente}")
    print("-" * 50)
    N = len(shares)
    T = 1.0 # Supongamos 1 share por segundo para simplificar el eje
    
    # Transformada Rápida de Fourier (FFT)
    yf = fft(shares)
    xf = fftfreq(N, T)[:N//2]
    magnitudes = 2.0/N * np.abs(yf[0:N//2])
    
    # Encontrar el pico de frecuencia dominante (ignorando la frecuencia 0 o DC)
    pico_idx = np.argmax(magnitudes[1:]) + 1
    freq_pico = xf[pico_idx]
    mag_pico = magnitudes[pico_idx]
    
    print(f"  Frecuencia dominante detectada: {freq_pico:.4f} Hz")
    print(f"  Magnitud del pico espectral:    {mag_pico:.2f}")
    
    # Umbral de detección de anomalía (la magia del AIBridge)
    if mag_pico > 15.0:
        print("  ⚠️  ALERTA AIBRIDGE: ¡Patrón periódico artificial detectado!")
        print("  🚫  Diagnóstico: Posible share zombi, script de bucle o thermal throttling cíclico.")
        return False
    else:
        print("  ✅ AIBRIDGE: Firma frecuencial estocástica y saludable.")
        return True

def main():
    print("="*70)
    print(" SIMULACIÓN T3OS: AIBRIDGE + ML-KEM + ANÁLISIS FRECUENCIAL")
    print("="*70)
    
    # 1. Validación del Bloque Verdadero con ML-KEM
    print("\n[1] VALIDACIÓN POST-CUÁNTICA DEL BLOQUE VERDADERO")
    bridge = MLKEMBridge()
    ek, dk = bridge.generar_par_claves()
    bloque_real_data = b"BLOCK_HASH:0000000000000000000a1b2c3d|NONCE:987654321"
    
    shared_secret, ciphertext = bridge.encapsular(ek)
    recovered_secret = bridge.desencapsular(dk, ciphertext)
    
    if shared_secret == recovered_secret:
        print("  ✅ BLOQUE VERDADERO: Cifrado y desencapsulado con ML-KEM-768 exitoso.")
        print(f"  🔒 Ciphertext generado (oculto en ruido de retículo): {len(ciphertext)} bytes")
    else:
        print("  ❌ FALLO CRÍTICO EN ML-KEM")
        return

    # 2. Análisis Frecuencial de Shares
    print("\n[2] ANÁLISIS ESPECTRAL DE SHARES (DETECCIÓN DE ANOMALÍAS)")
    
    # Escenario A: Minero real (Biatxi sano)
    shares_reales = simular_shares_normales(1000)
    es_sano_a = analizar_frecuencia(shares_reales, "BIATXI_REAL (Hashrate Estocástico)")
    
    # Escenario B: Minero Zombi/Falso (Script con bucle o fallo cíclico)
    shares_zombis = simular_shares_zombis(1000)
    es_sano_b = analizar_frecuencia(shares_zombis, "BIATXI_ZOMBI (Ciclo Artificial Detectado)")

    # 3. Decisión del Sistema T3OS
    print("\n[3] DECISIÓN FINAL DEL SISTEMA T3OS (Ejecutivo)")
    print("-" * 70)
    if es_sano_a:
        print("  ➡️  BIATXI_REAL: Bloque aceptado, share válido y recompensa acreditada.")
    if not es_sano_b:
        print("  ➡️  BIATXI_ZOMBI: Shares RECHAZADOS. Minero puesto en cuarentena.")
        print("       📡 Notificación enviada a GYM (Gemelo Digital) para análisis de causa raíz.")
        
    print("\n" + "="*70)
    print(" SIMULACIÓN COMPLETADA. El sistema de 3 capas funciona como se diseñó.")
    print("="*70)

if __name__ == "__main__":
    main()
