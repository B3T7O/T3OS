#!/bin/bash
echo "================================"
echo "T3OS-PQ-Crypto Development Env"
echo "================================"

# Activar entorno virtual
if [ -f venv/bin/activate ]; then
    source venv/bin/activate
else
    echo "⚠ venv no encontrado, creándolo..."
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip
    pip install numpy scipy matplotlib pandas scikit-learn pqc-kyber
fi

echo "Python: $(python --version)"
echo "Directorio: $(pwd)"
echo "Entorno virtual: $VIRTUAL_ENV"
echo ""

# Verificar bridge PQ
python pq_integration/ml_kem_bridge.py 2>&1 | head -20

echo ""
echo "================================"
echo "Comandos útiles:"
echo "  - python pq_integration/ml_kem_bridge.py"
echo "  - python core/ai_bridge.py"
echo "  - python gym/env_twin.py"
echo "  - python tools/fourier_lab.py"
echo "================================"
