#!/usr/bin/env python3
"""
tools/seal_casco_events.py — Sello PQ en cadena para los eventos de El Casco.

Cada lote de líneas nuevas de logs/proxy_events.jsonl se firma con ML-DSA-65:
    payload_n = sha256(lote_n) || sha256_lote_{n-1}
    sello_n   = ML-DSA.sign(payload_n)

Propiedad de cadena: alterar o borrar UNA línea de cualquier lote rompe el
hash de ese lote y la verificación de TODOS los sellos posteriores.
"""
import base64
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pq_armor import PQIdentity  # noqa: E402

EVENTS = ROOT / "logs" / "proxy_events.jsonl"
SEALS = ROOT / "data" / "processed" / "casco_seals.jsonl"
STATE = ROOT / "data" / "processed" / "casco_seal_state.json"
MAX_BATCH = 500  # líneas por sello


def lineas_completas() -> list[bytes]:
    lines = EVENTS.read_bytes().splitlines(keepends=True)
    if lines and not lines[-1].endswith(b"\n"):
        lines.pop()          # última línea a medio escribir: no se sella aún
    return lines


def main() -> int:
    if not EVENTS.exists():
        print("sin eventos aún; nada que sellar")
        return 0

    state = (json.loads(STATE.read_text())
             if STATE.exists() else {"lines_sealed": 0, "last_hash": "0" * 64})

    lines = lineas_completas()
    if len(lines) < state["lines_sealed"]:
        print(f"⚠️ Eventos truncados/rotados ({len(lines)} < {state['lines_sealed']}). "
              f"Archiva casco_seals.jsonl y borra {STATE.name} para iniciar cadena nueva.")
        return 1

    nuevas = lines[state["lines_sealed"]:]
    if not nuevas:
        print(f"sin líneas nuevas (selladas: {state['lines_sealed']})")
        return 0

    ident = PQIdentity("casco-proxy")
    pk16 = hashlib.sha256(ident.public_bytes).hexdigest()[:16]
    SEALS.parent.mkdir(parents=True, exist_ok=True)

    selladas = 0
    for i in range(0, len(nuevas), MAX_BATCH):
        lote = nuevas[i:i + MAX_BATCH]
        lote_hash = hashlib.sha256(b"".join(lote)).hexdigest()
        record = {
            "alg": "ML-DSA-65",
            "pk_sha256_16": pk16,
            "first_line": state["lines_sealed"] + selladas + 1,
            "n_lines": len(lote),
            "batch_sha256": lote_hash,
            "prev_batch_sha256": state["last_hash"],
            "sig": base64.b64encode(ident.sign(lote_hash + state["last_hash"]).encode()
                                    if False else ident.sign((lote_hash + state["last_hash"]).encode())).decode(),
        }
        with SEALS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        state["last_hash"] = lote_hash
        selladas += len(lote)

    state["lines_sealed"] += selladas
    STATE.write_text(json.dumps(state))
    print(f"✅ selladas {selladas} líneas nuevas | total sellado: {state['lines_sealed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
