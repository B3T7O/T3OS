import json
import hashlib
import hmac
from pathlib import Path
from collections import defaultdict

# Clave secreta para el sello de integridad (en producción real, esto viene de un gestor de secretos)
# Usamos una clave fija de ejemplo para demostrar el mecanismo de sellado real.
SECRET_KEY = b"T3OS_PROD_INTEGRITY_KEY_2026_DO_NOT_SHARE"

def analizar_nonces(ruta_archivo):
    """
    Analiza nonces en busca de duplicados por altura de bloque.
    Esto es determinista: un nonce repetido en el mismo height es una anomalía definitiva.
    """
    path = Path(ruta_archivo)
    if not path.exists():
        return {"error": f"Archivo no encontrado: {ruta_archivo}"}

    # Diccionario para rastrear nonces por altura de bloque
    # Estructura: { height: { nonce: [lista de timestamps] } }
    historial_nonces = defaultdict(lambda: defaultdict(list))
    total_registros = 0
    anomalías = []

    try:
        with open(path, 'r', encoding='utf-8') as f:
            for linea in f:
                if not linea.strip():
                    continue
                try:
                    data = json.loads(linea)
                    height = data.get('height')
                    nonce = data.get('nonce')
                    ts = data.get('timestamp')
                    
                    if height is not None and nonce is not None:
                        total_registros += 1
                        historial_nonces[height][nonce].append(ts)
                        
                        # Si vemos el nonce más de una vez en el mismo height, es una anomalía
                        if len(historial_nonces[height][nonce]) > 1:
                            anomalías.append({
                                "height": height,
                                "nonce": nonce,
                                "repeticiones": len(historial_nonces[height][nonce]),
                                "timestamps": historial_nonces[height][nonce]
                            })
                except json.JSONDecodeError:
                    continue

        # Generar reporte
        es_valido = len(anomalías) == 0
        
        reporte = {
            "total_registros_analizados": total_registros,
            "bloques_unicos": len(historial_nonces),
            "anomalias_detectadas": len(anomalías),
            "estado": "VALIDO" if es_valido else "FRAUDE_DETECTADO_NONCES_DUPLICADOS",
            "detalles_anomalias": anomalías[:10] # Mostrar máximo 10 para no saturar
        }

        # SELLO CRIPtográfico REAL (HMAC-SHA256)
        # Esto garantiza que el reporte no fue alterado después de su generación.
        reporte_bytes = json.dumps(reporte, sort_keys=True).encode('utf-8')
        sello = hmac.new(SECRET_KEY, reporte_bytes, hashlib.sha256).hexdigest()
        reporte["sello_integridad_hmac_sha256"] = sello

        return reporte

    except Exception as e:
        return {"error": f"Fallo en el análisis: {str(e)}"}

if __name__ == "__main__":
    print("="*70)
    print(" T3OS: DETECTOR DETERMINISTA DE NONCES (PRODUCCIÓN)")
    print("="*70)
    
    # Usamos el archivo que encontramos. Si hay otro con más densidad de nonces, se puede cambiar.
    ruta_datos = "data/processed/pulse_series.jsonl"
    print(f"\n[1] Analizando: {ruta_datos}")
    
    resultado = analizar_nonces(ruta_datos)
    
    if "error" in resultado:
        print(f"  ❌ Error: {resultado['error']}")
    else:
        print(f"  ✅ Registros analizados: {resultado['total_registros_analizados']}")
        print(f"  ✅ Bloques únicos: {resultado['bloques_unicos']}")
        print(f"  🔍 Anomalías (nonces duplicados): {resultado['anomalias_detectadas']}")
        print(f"  🛡️  Estado del sistema: {resultado['estado']}")
        print(f"  🔒 Sello de integridad (HMAC-SHA256): {resultado['sello_integridad_hmac_sha256'][:32]}...")
        
        if resultado['estado'] == "FRAUDE_DETECTADO_NONCES_DUPLICADOS":
            print("\n  ⚠️  ACCIÓN REQUERIDA: El sistema ha detectado trabajo duplicado/fabricado.")
            print("  🚫  El AI Bridge debe ser bloqueado para evitar decisiones basadas en datos corruptos.")
        else:
            print("\n  ✅  CONCLUSIÓN: La secuencia de nonces es matemáticamente válida.")
            
    print("="*70)
