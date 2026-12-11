"""
pq_armor.py — Armadura post-cuántica de producción para t3os.

Confidencialidad: X25519 + ML-KEM-768 (FIPS 203) -> HKDF-SHA256 -> AES-256-GCM
Autenticidad:     ML-DSA-65 (FIPS 204) firma el transcript del handshake

Fail-closed: cualquier anomalía (tamaño, firma, confirmación, replay) aborta.
Reemplaza el modo [EXPERIMENTAL/SHADOW] basado en kyber-py (Python puro,
no constant-time). Backend: pyca/cryptography >= 45 (OpenSSL 3.5 embebido).
"""
from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import mlkem, mldsa, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

LABEL = b"t3os-mining-channel-v1"
X25519_PUB, EK768, CT768, SIG65 = 32, 1184, 1088, 3309
HELLO_LEN = X25519_PUB + EK768
RESP_LEN = X25519_PUB + CT768 + SIG65 + 32      # +32 = key confirmation
DEFAULT_KEYDIR = Path.home() / ".t3os" / "keys"


class PQIdentity:
    """Identidad de largo plazo del nodo (ML-DSA-65).
    Privada en PKCS8-DER con permisos 0600. Producción real: KMS/HSM."""

    def __init__(self, name: str, keydir: Path = DEFAULT_KEYDIR):
        self.name = name
        self.keydir = Path(keydir)
        self.keydir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.keydir, 0o700)
        self._sk_path = self.keydir / f"{name}.mldsa65.sk.der"
        self._pk_path = self.keydir / f"{name}.mldsa65.pub"
        if self._sk_path.exists():                       # persistencia: carga
            self.sk = serialization.load_der_private_key(
                self._sk_path.read_bytes(), password=None)
            self.pk = self.sk.public_key()
        else:                                            # primera vez: genera
            self.sk = mldsa.MLDSA65PrivateKey.generate()
            self.pk = self.sk.public_key()
            self._sk_path.write_bytes(self.sk.private_bytes(
                serialization.Encoding.DER,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption()))
            os.chmod(self._sk_path, 0o600)
            self._pk_path.write_bytes(self.pk.public_bytes_raw())
            os.chmod(self._pk_path, 0o644)

    @property
    def public_bytes(self) -> bytes:
        return self.pk.public_bytes_raw()

    def sign(self, data: bytes) -> bytes:
        return self.sk.sign(data)


@dataclass
class InitiatorState:
    x: x25519.X25519PrivateKey
    kem: mlkem.MLKEM768PrivateKey
    hello: bytes


def initiator_hello() -> InitiatorState:
    """Lado MINERO: efímeras X25519 + ML-KEM-768 (patrón X25519MLKEM768)."""
    x = x25519.X25519PrivateKey.generate()
    kem = mlkem.MLKEM768PrivateKey.generate()
    hello = x.public_key().public_bytes_raw() + kem.public_key().public_bytes_raw()
    return InitiatorState(x, kem, hello)


def _derive(ss_x: bytes, ss_kem: bytes, transcript: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32,
                salt=transcript, info=LABEL).derive(ss_x + ss_kem)


def responder_accept(identity: PQIdentity, hello: bytes) -> tuple[bytes, bytes]:
    """Lado POOL: valida, encapsula contra la ek del minero, firma transcript."""
    if len(hello) != HELLO_LEN:
        raise ValueError(f"client_hello inválido: {len(hello)} != {HELLO_LEN}")
    px = x25519.X25519PrivateKey.generate()
    ek_miner = mlkem.MLKEM768PublicKey.from_public_bytes(hello[X25519_PUB:])
    ss_kem, ct = ek_miner.encapsulate()
    ss_x = px.exchange(x25519.X25519PublicKey.from_public_bytes(hello[:X25519_PUB]))
    transcript = hello + px.public_key().public_bytes_raw() + ct
    key = _derive(ss_x, ss_kem, transcript)
    confirm = hmac.new(key, b"t3os-confirm", hashlib.sha256).digest()
    response = (px.public_key().public_bytes_raw() + ct
                + identity.sign(transcript) + confirm)
    return response, key


def initiator_finish(state: InitiatorState, pool_pk: bytes, response: bytes) -> bytes:
    """Lado MINERO: verifica firma del pool (fail-closed) y deriva la clave."""
    if len(response) != RESP_LEN:
        raise ValueError(f"respuesta inválida: {len(response)} != {RESP_LEN}")
    px_raw = response[:X25519_PUB]
    ct = response[X25519_PUB:X25519_PUB + CT768]
    sig = response[X25519_PUB + CT768:X25519_PUB + CT768 + SIG65]
    confirm = response[X25519_PUB + CT768 + SIG65:]
    transcript = state.hello + px_raw + ct
    mldsa.MLDSA65PublicKey.from_public_bytes(pool_pk).verify(sig, transcript)
    ss_x = state.x.exchange(x25519.X25519PublicKey.from_public_bytes(px_raw))
    ss_kem = state.kem.decapsulate(ct)
    key = _derive(ss_x, ss_kem, transcript)
    if not hmac.compare_digest(confirm,
                               hmac.new(key, b"t3os-confirm", hashlib.sha256).digest()):
        raise ValueError("key confirmation falló (posible manipulación)")
    return key


class Channel:
    """AES-256-GCM, nonces por contador, anti-replay y binding de dirección.
    send_ctx/recv_ctx van CRUZADOS e idénticos en ambos extremos:
    minero: send=b"m>p" recv=b"p>m"  |  pool: send=b"p>m" recv=b"m>p".
    Así un frame m>p jamás se acepta en la dirección p>m (anti-reflexión)."""

    def __init__(self, key: bytes, send_ctx: bytes, recv_ctx: bytes):
        self._aead = AESGCM(key)
        self._send_ctx, self._recv_ctx = send_ctx, recv_ctx
        self._send_seq = 0
        self._recv_seq = 0

    def seal(self, plaintext: bytes) -> bytes:
        seq = self._send_seq
        self._send_seq += 1
        nonce = seq.to_bytes(12, "big")       # contador: nunca se repite por clave
        return seq.to_bytes(8, "big") + self._aead.encrypt(
            nonce, plaintext, self._send_ctx + seq.to_bytes(8, "big"))

    def open(self, frame: bytes) -> bytes:
        if len(frame) < 8 + 16:
            raise ValueError("frame truncado")
        seq = int.from_bytes(frame[:8], "big")
        if seq < self._recv_seq:
            raise ValueError(f"REPLAY detectado (seq {seq} < {self._recv_seq})")
        pt = self._aead.decrypt(seq.to_bytes(12, "big"), frame[8:],
                                self._recv_ctx + seq.to_bytes(8, "big"))
        self._recv_seq = seq + 1
        return pt


def self_test() -> None:
    print("== pq_armor self-test ==")
    pool_id = PQIdentity("pool-test")

    st = initiator_hello()
    resp, k_pool = responder_accept(pool_id, st.hello)
    k_miner = initiator_finish(st, pool_id.public_bytes, resp)
    assert hmac.compare_digest(k_pool, k_miner)
    print(f"[ok] handshake híbrido | clave de sesión idéntica ({len(k_miner)}B)")

    cm = Channel(k_miner, b"miner>pool", b"pool>miner")
    cp = Channel(k_pool, b"pool>miner", b"miner>pool")
    share = b'{"miner":"t3os-01","hashes":123456789}'
    f1 = cm.seal(share)
    assert cp.open(f1) == share
    assert cm.open(cp.seal(b'{"job":"next","height":900001}')) == \
        b'{"job":"next","height":900001}'
    print("[ok] canal AES-256-GCM bidireccional")

    try:
        cp.open(f1)
        raise AssertionError("replay no detectado")
    except ValueError as e:
        print(f"[ok] anti-replay: {e}")

    st2 = initiator_hello()
    resp2, _ = responder_accept(pool_id, st2.hello)
    tampered = resp2[:-32] + bytes(32)        # corrompe la key confirmation
    try:
        initiator_finish(st2, pool_id.public_bytes, tampered)
        raise AssertionError("manipulación no detectada")
    except (InvalidSignature, ValueError) as e:
        print(f"[ok] fail-closed ante manipulación: {type(e).__name__}")

    print("== TODO OK: armadura PQ lista para integrarse ==")


if __name__ == "__main__":
    self_test()
