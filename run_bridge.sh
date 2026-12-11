#!/usr/bin/env bash
# Checklist: "ejecución dentro del entorno virtual correcto"
# Espejo del comando de producción (main() + sleep 300 + restart),
# pero con el python del venv que SÍ tiene cryptography>=45 (mldsa/mlkem).
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/python -u -c "import sys, time; sys.path.insert(0,'$(pwd)'); from core.ai_bridge import main; main(); time.sleep(300)"
