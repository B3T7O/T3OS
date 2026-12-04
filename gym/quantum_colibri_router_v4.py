#!/usr/bin/env python3
"""
EXP-082: QUANTUM COLIBRI v4
- Shor ECDLP (juguete): generador válido + cálculo del orden. Sigue siendo
  fuerza bruta clásica; Shor real encontraría el orden/logaritmo con QFT.
- Grover REAL: simulación de vector de estado (numpy) con oráculo y difusor.
- Shor FACTORIZACION real (simulado, QFT por FFT) para N chicos
- Experto poscuantico: firma Lamport (hash) real + tabla ML-KEM/ML-DSA/SLH-DSA/Falcon
- XMSS-like: arbol de Merkle sobre WOTS (w=16), firma muchas veces, con estado
- Riemann: pi(x) contra li(x) (aproximación ligada a la distribución de primos).
"""
import hashlib
import math
import os
import random
import sys
from fractions import Fraction
import numpy as np

# ---------------- Curva de juguete y^2 = x^3 + 7 (mod 97) ----------------
P, A, B = 97, 0, 7


def inv(a):
    return pow(a, -1, P)


def add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    if p1[0] == p2[0] and (p1[1] + p2[1]) % P == 0:
        return None
    if p1 == p2:
        lam = (3 * p1[0] ** 2 + A) * inv(2 * p1[1]) % P
    else:
        lam = (p2[1] - p1[1]) * inv(p2[0] - p1[0]) % P
    x3 = (lam * lam - p1[0] - p2[0]) % P
    return (x3, (lam * (p1[0] - x3) - p1[1]) % P)


def mul(k, pt):
    res, addend = None, pt
    while k:
        if k & 1:
            res = add(res, addend)
        addend = add(addend, addend)
        k >>= 1
    return res


def find_generator():
    for x in range(P):
        rhs = (x ** 3 + A * x + B) % P
        for y in range(1, P):  # y != 0 evita puntos de orden 2
            if (y * y) % P == rhs:
                return (x, y)
    raise RuntimeError("sin puntos en la curva")


def order(g):
    r, q = 1, g
    while q is not None:
        q = add(q, g)
        r += 1
    return r


class ShorExpert:
    def __init__(self):
        self.G = find_generator()
        self.r = order(self.G)

    def attack(self, d):
        print("\n[Experto Shor] ECDLP en curva de juguete")
        print(f"   G = {self.G}, orden r = {self.r} (esto es lo que Shor halla con QFT)")
        Q = mul(d, self.G)
        print(f"   Llave pública Q = {Q}")
        for cand in range(1, self.r):
            if mul(cand, self.G) == Q:
                print(f"   Llave privada recuperada: {cand} (fuerza bruta clásica)")
                return cand
        return None


# ---------------- Grover real (vector de estado) ----------------
class GroverExpert:
    def __init__(self, n_qubits=12, difficulty=2):
        self.n = n_qubits
        self.N = 2 ** n_qubits
        self.prefix = "0" * difficulty

    def oracle_marks(self):
        return [i for i in range(self.N)
                if hashlib.sha256(str(i).encode()).hexdigest().startswith(self.prefix)]

    def attack(self):
        marked = self.oracle_marks()
        M = len(marked)
        print(f"\n[Experto Grover] N={self.N} estados, {M} soluciones (prefijo '{self.prefix}')")
        if M == 0:
            print("   Sin soluciones en este espacio.")
            return None
        iters = max(1, int(math.floor(math.pi / 4 * math.sqrt(self.N / M))))
        psi = np.full(self.N, 1 / math.sqrt(self.N))
        mask = np.zeros(self.N, dtype=bool)
        mask[marked] = True
        for k in range(1, iters + 1):
            psi[mask] *= -1                 # oráculo
            psi = 2 * psi.mean() - psi      # difusor
            print(f"   iteración {k:2d}: P(acierto) = {np.sum(psi[mask] ** 2):.4f}")
        probs = psi ** 2
        found = int(np.random.choice(self.N, p=probs / probs.sum()))
        ok = found in marked
        print(f"   Medición: {found} -> {'solución válida' if ok else 'fallo'}")
        print(f"   Clásico esperado ~{self.N // M} intentos; Grover {iters} iteraciones")
        return found if ok else None


# ---------------- Riemann: pi(x) vs li(x) ----------------
class RiemannExpert:
    def attack(self, x=100000):
        print(f"\n[Experto Riemann] pi(x) vs li(x), x={x}")
        sieve = np.ones(x + 1, dtype=bool)
        sieve[:2] = False
        for i in range(2, int(x ** 0.5) + 1):
            if sieve[i]:
                sieve[i * i::i] = False
        pi_x = int(sieve.sum())
        t = np.linspace(2, x, 2_000_000)
        li = float(np.sum((1 / np.log(t[:-1]) + 1 / np.log(t[1:])) / 2 * np.diff(t)))
        print(f"   pi(x) = {pi_x}, li(x) ~ {li:.1f}, error = {li - pi_x:.1f}")
        print(f"   cota bajo RH: |pi(x)-li(x)| < sqrt(x)*ln(x)/(8*pi) ~ {math.sqrt(x) * math.log(x) / (8 * math.pi):.1f}")


# ---------------- Shor real: factorizacion (QFT simulada) ----------------
class ShorFactorExpert:
    """Simula el circuito de Shor: superposicion -> f(x)=a^x mod N -> medir
    registro de trabajo -> QFT (FFT) -> medir -> fracciones continuas -> periodo r."""

    def find_period(self, a, N):
        Q = 2 ** math.ceil(math.log2(N * N))
        f = np.empty(Q, dtype=np.int64)
        v = 1
        for x in range(Q):
            f[x] = v
            v = (v * a) % N
        measured = f[random.randrange(Q)]            # colapso del registro de trabajo
        amp = (f == measured).astype(complex)
        amp /= np.linalg.norm(amp)
        spec = np.fft.fft(amp) / math.sqrt(Q)        # QFT
        probs = np.abs(spec) ** 2
        y = int(np.random.choice(Q, p=probs / probs.sum()))
        r = Fraction(y, Q).limit_denominator(N).denominator
        return r if pow(a, r, N) == 1 else None

    def attack(self, N):
        print(f"\n[Experto Shor-Factor] N = {N}")
        if N % 2 == 0:
            return 2, N // 2
        for intento in range(1, 101):
            a = random.randrange(2, N)
            if math.gcd(a, N) > 1:
                continue  # demo: forzamos la parte cuantica (periodo)
            r = self.find_period(a, N)
            if r is None or r % 2:
                continue
            x = pow(a, r // 2, N)
            if x == N - 1:
                continue
            p = math.gcd(x - 1, N)
            if 1 < p < N:
                print(f"   intento {intento}: a={a}, periodo r={r} -> {N} = {p} x {N // p}")
                return p, N // p
        print("   sin exito (reintenta)")
        return None


# ---------------- Experto poscuantico ----------------
class LamportOTS:
    """Firma de un solo uso basada SOLO en SHA-256: resistente a Shor."""

    def __init__(self):
        self.sk = [[os.urandom(32) for _ in range(256)] for _ in range(2)]
        self.pk = [[hashlib.sha256(s).digest() for s in row] for row in self.sk]

    @staticmethod
    def _bits(msg):
        d = int.from_bytes(hashlib.sha256(msg).digest(), "big")
        return [(d >> (255 - i)) & 1 for i in range(256)]

    def sign(self, msg):
        return [self.sk[b][i] for i, b in enumerate(self._bits(msg))]

    @staticmethod
    def verify(pk, msg, sig):
        bits = LamportOTS._bits(msg)
        return all(hashlib.sha256(sig[i]).digest() == pk[b][i] for i, b in enumerate(bits))


class PostQuantumExpert:
    TABLA = [  # (esquema, uso, clave publica B, firma/ciphertext B, base matematica)
        ("ECDSA secp256k1 (Bitcoin hoy)", "firma", 33, 72, "ECDLP  -> roto por Shor"),
        ("ML-KEM-768 (Kyber)", "KEM", 1184, 1088, "retículos (MLWE)"),
        ("ML-DSA-65 (Dilithium)", "firma", 1952, 3309, "retículos (MLWE/MSIS)"),
        ("Falcon-512", "firma", 897, 666, "retículos NTRU"),
        ("SLH-DSA-128s (SPHINCS+)", "firma", 32, 7856, "solo hashes"),
        ("Lamport (esta demo)", "firma 1 uso", 16384, 8192, "solo hashes"),
    ]

    def attack(self):
        print("\n[Experto Poscuantico] firma basada en hashes (Lamport)")
        ots = LamportOTS()
        msg = b"tx: enviar 0.1 BTC a bc1q..."
        sig = ots.sign(msg)
        ok = LamportOTS.verify(ots.pk, msg, sig)
        bad = LamportOTS.verify(ots.pk, msg + b"!", sig)
        print(f"   firma valida: {ok} | mensaje alterado acepta: {bad}")
        assert ok and not bad
        print(f"\n   {'Esquema':32s}{'Uso':13s}{'PK (B)':>8s}{'Sig/CT (B)':>12s}  Base")
        for n, u, pk, s, b in self.TABLA:
            print(f"   {n:32s}{u:13s}{pk:8d}{s:12d}  {b}")
        print("   Nota: Lamport solo firma UNA vez por clave; SLH-DSA/XMSS resuelven eso.")


# ---------------- XMSS-like: Merkle + WOTS (solo SHA-256) ----------------
class XMSS:
    """Firma con estado (2**h firmas). Estilo XMSS/RFC 8391, pero NO es
    compatible con el RFC: es educativo. Parametros: n=32, w=16, len=67."""
    N, W, L1, L2 = 32, 16, 64, 3
    L = L1 + L2

    def __init__(self, height=4, seed=None, state_path=None):
        # === EXP-088: Reacción prospectiva al riesgo cuántico (Nash/Colibri) ===
        q_risk = state.get('quantum_risk_score', 0.0) if isinstance(state, dict) else 0.0
        if q_risk > 0.4:
            # Equilibrio de Nash: ante amenaza cuántica, priorizar estabilidad sobre agresividad
            state['strategy_override'] = 'defensive_pq_ready'
            state['min_confidence'] = max(state.get('min_confidence', 0.8), 0.95)
        self.h = height
        self.seed = seed or os.urandom(32)
        self.pub_seed = hashlib.sha256(b"pub" + self.seed).digest()
        self.state_path = state_path
        self.idx = 0
        if state_path and os.path.exists(state_path):
            self.idx = int(open(state_path).read().strip())
        self.levels = [[self._wots_pk(i) for i in range(2 ** height)]]
        for lv in range(height):
            prev = self.levels[-1]
            self.levels.append([self._node(lv + 1, j, prev[2 * j], prev[2 * j + 1])
                                for j in range(len(prev) // 2)])
        self.root = self.levels[-1][0]

    # --- primitivas ---
    @staticmethod
    def _H(*parts):
        return hashlib.sha256(b"".join(parts)).digest()

    def _prf(self, i, c):
        return self._H(b"\x00", self.seed, i.to_bytes(4, "big"), c.to_bytes(2, "big"))

    @staticmethod
    def _chain(pub_seed, x, i, c, start, steps):
        for s in range(start, start + steps):
            x = XMSS._H(b"\x02", pub_seed, i.to_bytes(4, "big"), c.to_bytes(2, "big"), bytes([s]), x)
        return x

    @staticmethod
    def _node(level, j, left, right, pub_seed=None):
        return XMSS._H(b"\x01", level.to_bytes(1, "big"), j.to_bytes(4, "big"), left, right)

    @staticmethod
    def _leaf(pub_seed, i, ends):
        return XMSS._H(b"\x03", pub_seed, i.to_bytes(4, "big"), b"".join(ends))

    @classmethod
    def _digits(cls, i, msg):
        d = hashlib.sha256(b"\x04" + i.to_bytes(4, "big") + msg).digest()
        nib = [x for b in d for x in (b >> 4, b & 15)]
        csum = sum(cls.W - 1 - x for x in nib)
        return nib + [(csum >> 8) & 15, (csum >> 4) & 15, csum & 15]

    def _wots_pk(self, i):
        ends = [self._chain(self.pub_seed, self._prf(i, c), i, c, 0, self.W - 1) for c in range(self.L)]
        return self._leaf(self.pub_seed, i, ends)

    # --- API ---
    @property
    def public_key(self):
        return (self.root, self.pub_seed)

    def remaining(self):
        return 2 ** self.h - self.idx

    def sign(self, msg):
        if self.idx >= 2 ** self.h:
            raise RuntimeError("XMSS agotada: genera un arbol nuevo")
        i = self.idx
        self.idx += 1                      # avanzar y PERSISTIR antes de devolver la firma
        if self.state_path:
            tmp = self.state_path + ".tmp"
            with open(tmp, "w") as f:
                f.write(str(self.idx))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.state_path)
        digs = self._digits(i, msg)
        wots = [self._chain(self.pub_seed, self._prf(i, c), i, c, 0, d) for c, d in enumerate(digs)]
        auth, j = [], i
        for lv in range(self.h):
            auth.append(self.levels[lv][j ^ 1])
            j >>= 1
        return {"idx": i, "wots": wots, "auth": auth}

    @classmethod
    def verify(cls, public_key, msg, sig):
        root, pub_seed = public_key
        try:
            i, wots, auth = sig["idx"], sig["wots"], sig["auth"]
            if len(wots) != cls.L or i >= 2 ** len(auth):
                return False
            digs = cls._digits(i, msg)
            ends = [cls._chain(pub_seed, x, i, c, d, cls.W - 1 - d)
                    for c, (x, d) in enumerate(zip(wots, digs))]
            node, j = cls._leaf(pub_seed, i, ends), i
            for lv, sib in enumerate(auth):
                left, right = (node, sib) if j % 2 == 0 else (sib, node)
                node = cls._node(lv + 1, j >> 1, left, right)
                j >>= 1
            return hmac_compare(node, root)
        except Exception:
            return False

    @staticmethod
    def sig_size(sig):
        return 4 + len(sig["wots"]) * 32 + len(sig["auth"]) * 32


def hmac_compare(a, b):
    import hmac
    return hmac.compare_digest(a, b)


class XMSSExpert:
    def attack(self):
        print("\n[Experto XMSS] Merkle + WOTS: firma MUCHAS veces con una sola clave publica")
        h = 4
        x = XMSS(height=h)
        pk = x.public_key
        print(f"   Raiz publica (32B): {x.root.hex()[:32]}...  capacidad: {2 ** h} firmas")
        sigs = []
        for k in range(5):
            m = f"tx #{k}: enviar {0.1 * (k + 1):.1f} BTC".encode()
            s = x.sign(m)
            ok = XMSS.verify(pk, m, s)
            sigs.append((m, s))
            print(f"   firma {k} (idx={s['idx']}): valida={ok}")
            assert ok
        m0, s0 = sigs[0]
        assert not XMSS.verify(pk, m0 + b"!", s0), "mensaje alterado aceptado"
        assert not XMSS.verify(pk, sigs[1][0], s0), "firma cruzada aceptada"
        bad = dict(s0, wots=[bytes(32)] + s0["wots"][1:])
        assert not XMSS.verify(pk, m0, bad), "firma corrupta aceptada"
        print("   mensaje alterado / firma cruzada / firma corrupta: RECHAZADAS")
        print(f"   tamano firma: {XMSS.sig_size(s0)} B | clave publica: 64 B (raiz + semilla publica) | quedan {x.remaining()}")
        print("   ADVERTENCIA: es firma CON ESTADO. Reusar un indice rompe la seguridad;")
        print("   por eso sign() persiste el contador antes de devolver (state_path).")


# ---------------- Router ----------------
EXPERTOS = {
    "wallet": lambda: ShorExpert().attack(random.randint(2, 40)),
    "block": lambda: GroverExpert().attack(),
    "factor": lambda: [ShorFactorExpert().attack(n) for n in (15, 21, 35)],
    "pq": lambda: PostQuantumExpert().attack(),
    "xmss": lambda: XMSSExpert().attack(),
    "primes": lambda: RiemannExpert().attack(),
}


def colibri_router(target):
    print(f"\n[Router Colibri] objetivo: {target}")
    if target in EXPERTOS:
        return EXPERTOS[target]()
    print("   objetivo no reconocido. Opciones:", ", ".join(EXPERTOS))


if __name__ == "__main__":
    for t in (sys.argv[1:] or list(EXPERTOS)):
        colibri_router(t)
