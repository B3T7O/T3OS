"""
ML-KEM Bridge para T3OS
Integra criptografía post-cuántica con la arquitectura existente.
Basado en la implementación oficial educativa kyber-py.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class MLKEMBridge:
    def __init__(self):
        self.backend = None
        self.kem = None
        self._init_kem()
    
    def _init_kem(self):
        try:
            # Nombre correcto verificado en la documentación oficial de kyber-py
            from kyber_py.ml_kem import ML_KEM_768
            self.kem = ML_KEM_768
            self.backend = "kyber_py_ml_kem_768"
            print("[MLKEMBridge] Backend cargado: kyber_py (ML-KEM-768)")
        except ImportError as e:
            raise RuntimeError(f"No se pudo cargar ML-KEM. Error: {e}")

    def generar_par_claves(self):
        return self.kem.keygen()

    def encapsular(self, public_key):
        return self.kem.encaps(public_key)

    def desencapsular(self, secret_key, ciphertext):
        return self.kem.decaps(secret_key, ciphertext)

if __name__ == "__main__":
    print("Iniciando prueba de integración ML-KEM...")
    bridge = MLKEMBridge()
    
    ek, dk = bridge.generar_par_claves()
    print(f"✓ Claves generadas (ek: {len(ek)} bytes, dk: {len(dk)} bytes)")
    
    shared_secret, ciphertext = bridge.encapsular(ek)
    print(f"✓ Cifrado realizado (ciphertext: {len(ciphertext)} bytes)")
    
    recovered_secret = bridge.desencapsular(dk, ciphertext)
    
    assert shared_secret == recovered_secret
    print("✅ ¡ÉXITO! El secreto se recuperó correctamente. El puente ML-KEM está operativo.")
