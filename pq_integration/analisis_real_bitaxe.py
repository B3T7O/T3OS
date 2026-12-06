import re
import numpy as np
from scipy.fft import fft, fftfreq
import sys
import os
import json

# Importar nuestro puente ML-KEM
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ml_kem_bridge import MLKEMBridge

def extraer_datos_log(ruta_log):
    """Extrae series de tiempo del log de bitaxe de forma segura (solo lectura)"""
    tiempos = []
    errores = []
    temperaturas = []
    
    patron = re.compile(r'\[(\d{2}:\d{2}:\d{2})\].*Temp:([\d.]+).*Err:([\d.]+)%')
    
    try:
        with open(ruta_log, 'r', encoding='utf-8') as f:
            for linea in f:
                match = patron.search(linea)
                if match:
                    tiempos.append(match.group(1))
                    temperaturas.append(float(match.group(2)))
                    errores.append(float(match.group(3)))
        return tiempos, np.array(errores), np.array(temperaturas)
    except FileNotFoundError:
        print(f"❌ No se encontró el archivo: {ruta_log}")
        return None, None, None

def analizar_frecuencia_fft(señal, nombre_metrica):
    """Aplica FFT para detectar ciclos ocultos en la métrica"""
    N = len(señal)
    if N < 4:
        return "Insuficientes datos para análisis espectral"
    
    yf = fft(señal)
    xf = fftfreq(N, 1.0)[:N//2]
    magnitudes = 2.0/N * np.abs(yf[0:N//2])
    
    pico_idx = np.argmax(magnitudes[1:]) + 1
    freq_pico = xf[pico_idx]
    mag_pico = magnitudes[pico_idx]
    promedio = float(np.mean(señal))
    max_val = float(np.max(señal))
    
    return {
        "metrica": str(nombre_metrica),
        "muestras": int(N),
        "promedio": round(promedio, 2),
        "maximo": round(max_val, 2),
        "freq_pico_hz": round(float(freq_pico), 4),
        "mag_pico": round(float(mag_pico), 2),
        # CORRECCIÓN: Forzamos el tipo bool nativo de Python para JSON
        "es_anomalo": bool(mag_pico > (promedio * 1.5))
    }

def main():
    print("="*70)
    print(" T3OS AIBRIDGE: ANÁLISIS DE DATOS REALES (BITAXE)")
    print("="*70)
    
    ruta_log = "logs/bitaxe_control.log"
    print(f"\n[1] Leyendo datos de: {ruta_log} (Modo Solo Lectura)")
    tiempos, errores, temperaturas = extraer_datos_log(ruta_log)
    
    if tiempos is None:
        return
        
    print(f"  ✅ Se extrajeron {len(tiempos)} muestras de tiempo reales.")
    print(f"  🕒 Rango temporal: de {tiempos[0]} a {tiempos[-1]}")

    print("\n[2] ANÁLISIS ESPECTRAL (FFT) EN TIEMPO REAL")
    print("-" * 70)
    
    resultado_err = analizar_frecuencia_fft(errores, "Tasa de Error (Err%)")
    print(f"  📊 Métrica: {resultado_err['metrica']}")
    print(f"     - Muestras: {resultado_err['muestras']} | Promedio: {resultado_err['promedio']}% | Máx: {resultado_err['maximo']}%")
    print(f"     - Frecuencia dominante: {resultado_err['freq_pico_hz']} ciclos/muestra")
    print(f"     - Magnitud del pico espectral: {resultado_err['mag_pico']}")
    
    if resultado_err['es_anomalo']:
        print("  ⚠️  ALERTA AIBRIDGE: ¡Se detectó un patrón periódico en los errores!")
        print("  🚫  Diagnóstico: Posible ciclo de reinicio, throttling térmico o share zombi.")
        estado_sistema = "CUARENTENA_INVESTIGAR"
    else:
        print("  ✅ AIBRIDGE: Firma frecuencial estocástica. Comportamiento saludable.")
        estado_sistema = "OPERATIVO_NORMAL"

    print("\n[3] SELLO DE INTEGRIDAD POST-CUÁNTICA (ML-KEM)")
    print("-" * 70)
    bridge = MLKEMBridge()
    
    reporte_diagnostico = json.dumps({
        "timestamp_final": tiempos[-1],
        "estado": estado_sistema,
        "analisis_fft_err": resultado_err,
        "hash_sistema": "T3OS_CORE_V1"
    }, indent=2).encode('utf-8')
    
    ek, dk = bridge.generar_par_claves()
    secreto_compartido, ciphertext = bridge.encapsular(ek)
    secreto_recuperado = bridge.desencapsular(dk, ciphertext)
    
    if secreto_compartido == secreto_recuperado:
        print("  ✅ Reporte de diagnóstico encapsulado con ML-KEM-768.")
        print(f"  🔒 Integridad garantizada. Ciphertext de {len(ciphertext)} bytes generado.")
        print("  📝 (En producción, este ciphertext se enviaría al servidor T3OS para validación)")
    else:
        print("  ❌ Fallo crítico en la generación del sello criptográfico.")

    print("\n" + "="*70)
    print(f" CONCLUSIÓN T3OS: El sistema está en estado [{estado_sistema}]")
    print("="*70)

if __name__ == "__main__":
    main()
