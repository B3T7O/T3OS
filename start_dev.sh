#!/bin/bash
# Script de inicio rápido para desarrollo

echo "================================"
echo "T3OS-PQ-Crypto Development Env"
echo "================================"

# Activar entorno virtual
source venv/bin/activate

# Mostrar información del entorno
echo "Python: $(python --version)"
echo "Directorio: $(pwd)"
echo "Entorno virtual: $VIRTUAL_ENV"
echo ""

# Verificar dependencias
python verify_setup.py

echo ""
echo "================================"
echo "Comandos útiles:"
echo "  - jupyter notebook    # Iniciar Jupyter"
echo "  - pytest tests/       # Ejecutar tests"
echo "  - python -m src...    # Ejecutar módulos"
echo "================================"
