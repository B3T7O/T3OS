"""
core/pq_verdict.py — Sellado PQ de veredictos (FIPS 204, ML-DSA-65).

Reemplaza dos patrones incorrectos del ai_bridge:
1. El "sello ML-KEM": un KEM da confidencialidad, NO integridad (y era código muerto).
2. El HMAC con clave hardcodeada: cualquiera con el repo podía falsificar auditorías.

Con ML-DSA la integridad es asimétrica: firma la clave privada (0600 en
~/.t3os/keys/), verifica cualquiera con la pública. Fail-closed.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pq_armor import PQIdentity  # noqa: E402

_IDENTITY: PQIdentity | None = None


def _identity() -> PQIdentity:
    global _IDENTITY
    if _IDENTITY is None:
        _IDENTITY = PQIdentity("ai-bridge")   # persistente en ~/.t3os/keys/
    return _IDENTITY


def canonical(verdict: dict) -> bytes:
    """Serialización canónica: misma entrada -> mismos bytes -> misma firma."""
    return json.dumps(verdict, sort_keys=True, separators=(",", ":")).encode()


def seal_verdict(verdict: dict) -> dict:
    """Firma el veredicto y devuelve el registro para el audit log."""
    ident = _identity()
    sig = ident.sign(canonical(verdict))
    return {
        "alg": "ML-DSA-65",
        "pk_sha256_16": hashlib.sha256(ident.public_bytes).hexdigest()[:16],
        "sig": base64.b64encode(sig).decode(),
        "verdict": verdict,
    }


def verify_verdict(record: dict, pk_bytes: bytes | None = None) -> bool:
    """Verificación fail-closed: True SOLO si la firma es válida."""
    try:
        from cryptography.hazmat.primitives.asymmetric import mldsa

        pk = (mldsa.MLDSA65PublicKey.from_public_bytes(pk_bytes)
              if pk_bytes is not None else _identity().pk)
        pk.verify(base64.b64decode(record["sig"]), canonical(record["verdict"]))
        return True
    except Exception:
        return False
