#!/usr/bin/env python3
"""
tools/verify_casco_seals.py — Verificador de la cadena de sellos del Casco.

Uso: python tools/verify_casco_seals.py [ruta_eventos_alternativa]
La ruta alternativa permite probar tampering sin tocar el archivo real.
"""
import base64
import hashlib
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import mldsa

ROOT = Path(__file__).resolve().parent.parent
EVENTS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "logs" / "proxy_events.jsonl"
SEALS = ROOT / "data" / "processed" / "casco_seals.jsonl"
PK = Path.home() / ".t3os" / "keys" / "casco-proxy.mldsa65.pub"


def main() -> int:
    if not SEALS.exists():
        print("sin sellos aún"); return 1
    if not EVENTS.exists():
        print(f"sin eventos en {EVENTS}"); return 1

    pk_bytes = PK.read_bytes()
    pk16 = hashlib.sha256(pk_bytes).hexdigest()[:16]
    seals = [json.loads(l) for l in SEALS.read_text().splitlines() if l.strip()]
    lines = EVENTS.read_bytes().splitlines(keepends=True)

    prev = "0" * 64
    for n, s in enumerate(seals, 1):
        ini = s["first_line"] - 1
        lote = lines[ini:ini + s["n_lines"]]
        if len(lote) != s["n_lines"]:
            print(f"❌ sello {n}: menos líneas de las selladas (¿truncado?)"); return 1
        h = hashlib.sha256(b"".join(lote)).hexdigest()
        if h != s["batch_sha256"]:
            print(f"❌ sello {n}: CONTENIDO ALTERADO en líneas {s['first_line']}–{ini + s['n_lines']}"); return 1
        if s["prev_batch_sha256"] != prev:
            print(f"❌ sello {n}: cadena rota (lote previo alterado o sellos eliminados)"); return 1
        if s["pk_sha256_16"] != pk16:
            print(f"❌ sello {n}: firmado con otra clave"); return 1
        try:
            mldsa.MLDSA65PublicKey.from_public_bytes(pk_bytes).verify(
                base64.b64decode(s["sig"]), (h + prev).encode())
        except Exception:
            print(f"❌ sello {n}: firma ML-DSA inválida"); return 1
        prev = h

    total = sum(s["n_lines"] for s in seals)
    print(f"✅ CADENA ÍNTEGRA: {len(seals)} sellos | {total} líneas verificadas | ML-DSA-65 válida")
    return 0


if __name__ == "__main__":
    sys.exit(main())
