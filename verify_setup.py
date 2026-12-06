#!/usr/bin/env python3
"""Verifica que todas las dependencias están instaladas correctamente"""

import sys

def check_import(module_name, package_name=None):
    """Intenta importar un módulo y reporta el resultado"""
    package_name = package_name or module_name
    try:
        __import__(module_name)
        print(f"✓ {package_name} instalado correctamente")
        return True
    except ImportError as e:
        print(f"✗ {package_name} NO encontrado: {e}")
        return False

def main():
    print("=" * 60)
    print("Verificación de Entorno T3OS-PQ-Crypto")
    print("=" * 60)
    
    checks = [
        ("oqs", "liboqs-python (ML-KEM)"),
        ("numpy", "NumPy"),
        ("scipy", "SciPy"),
        ("matplotlib", "Matplotlib"),
        ("pandas", "Pandas"),
        ("sklearn", "Scikit-learn"),
    ]
    
    results = [check_import(mod, name) for mod, name in checks]
    
    print("=" * 60)
    if all(results):
        print("✓ TODAS las dependencias instaladas correctamente")
        print("✓ Entorno listo para desarrollo")
        return 0
    else:
        print("✗ Faltan dependencias, revisa la instalación")
        return 1

if __name__ == "__main__":
    sys.exit(main())
