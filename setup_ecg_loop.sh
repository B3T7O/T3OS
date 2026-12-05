#!/usr/bin/env bash
# ============================================================
#  T3OS - setup_ecg_loop.sh
#  1) Activa el BUCLE del gimnasio  (run_gym_loop.sh + loop_guard.sh)
#  2) Contador de CEROS (0% de error)  -> gym + bot + aprendizaje del gemelo
#  3) Bitcoin ECG (Monitor en Vivo del Epoch, 2016 bloques) -> bot + gym
#
#  Uso:   cd ~/T3OS && bash setup_ecg_loop.sh
#  Idempotente: puedes correrlo varias veces sin romper nada.
# ============================================================
T3OS="${T3OS_DIR:-$HOME/T3OS}"
echo "== T3OS setup: ECG de Bitcoin + Bucle + Contador de Ceros =="
echo "   repo: $T3OS"
[ -d "$T3OS" ] || { echo "ERROR: no existe $T3OS"; exit 1; }
cd "$T3OS" || exit 1
mkdir -p gym/twin gym/state gym/logs
if [ -x "$T3OS/venv/bin/python" ]; then PY="$T3OS/venv/bin/python"; else PY="$(command -v python3)"; fi
echo "   python: $PY"

cat > "$T3OS/gym/ecg_bitcoin.py" <<'T3OS_PY_ECG'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - Bitcoin ECG: Monitor en Vivo del Epoch (1 epoch = 2016 bloques)
======================================================================
Metricas que pide el informe del bot @T3OS:
- PROMEDIO EPOCH    : minutos promedio por bloque en este epoch
- CAMBIO ESTIMADO   : % de cambio de dificultad estimado al retarget
- BLOQUES RESTANTES : bloques que faltan para el ajuste de dificultad
Fuentes (en orden):
1) mempool.space /api/v1/difficulty-adjustment  (datos exactos del retarget)
2) blockchain.info /q/getblockcount             (solo altura -> estimado)
3) variable T3OS_HEIGHT_FILE (archivo con la altura que guarda el bot)
4) cache local gym/state/ecg_cache.json (ultima buena lectura, 5 min)
Uso desde el gym (el gemelo aprende de esto):
pulse()      -> dict listo para status.json
featurize(p) -> vector [4] normalizado para el gemelo
Uso desde el bot:
from gym.bot_sections import seccion_ecg
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
STATE_DIR = os.path.join(T3OS_DIR, "gym", "state")
CACHE_PATH = os.path.join(STATE_DIR, "ecg_cache.json")
EPOCH_LEN = 2016
TARGET_MIN = 10.0
_UA = {"User-Agent": "Mozilla/5.0 (compatible; T3OS-ECG/1.0)"}

def _http_get(url, timeout=6.0):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace").strip()

def _parse_hms(s):
    """'00:09:45' -> 9.75 minutos."""
    try:
        parts = [float(x) for x in str(s).split(":")]
        while len(parts) < 3:
            parts.insert(0, 0.0)
        h, m, sec = parts[-3:]
        return h * 60.0 + m + sec / 60.0
    except Exception:
        return None

def _load_cache(max_age_s):
    try:
        with open(CACHE_PATH) as f:
            c = json.load(f)
        age = time.time() - float(c.get("ts_epoch", 0))
        if age <= float(max_age_s) and isinstance(c.get("pulse"), dict):
            p = dict(c["pulse"])
            p["fuente"] = "cache(+" + str(int(age // 60)) + "m)"
            p["edad_s"] = int(age)
            return p
    except Exception:
        pass
    return None

def _save_cache(pulse):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = CACHE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"ts_epoch": time.time(), "pulse": pulse}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CACHE_PATH)
    except Exception:
        pass

def _from_height(h, fuente):
    off = h % EPOCH_LEN
    return {
        "bloque": int(h),
        "epoch_num": h // EPOCH_LEN + 1,
        "progreso_pct": round(100.0 * off / EPOCH_LEN, 2),
        "promedio_epoch_min": TARGET_MIN,
        "cambio_estimado_pct": 0.0,
        "bloques_restantes": EPOCH_LEN - off,
        "siguiente_retarget": (h // EPOCH_LEN + 1) * EPOCH_LEN,
        "fuente": fuente,
    }

def _from_mempool():
    raw = _http_get("https://mempool.space/api/v1/difficulty-adjustment")
    d = json.loads(raw)
    h = None
    try:
        h = int(_http_get("https://mempool.space/api/blocks/tip/height"))
    except Exception:
        h = None
    if h is None:
        try:
            h = int(d.get("nextRetargetHeight")) - int(d.get("remainingBlocks"))
        except Exception:
            h = None
    prom = _parse_hms(d.get("timeAvg")) or TARGET_MIN
    return {
        "bloque": h,
        "epoch_num": (h // EPOCH_LEN + 1) if h else None,
        "progreso_pct": round(float(d.get("progressPercent", 0.0)), 2),
        "promedio_epoch_min": round(float(prom), 2),
        "cambio_estimado_pct": round(float(d.get("difficultyChange", 0.0)), 2),
        "bloques_restantes": int(d.get("remainingBlocks", 0)),
        "siguiente_retarget": d.get("nextRetargetHeight"),
        "fuente": "mempool.space",
    }

def _from_blockchaininfo():
    h = int(float(_http_get("https://blockchain.info/q/getblockcount", timeout=6.0)))
    return _from_height(h, "blockchain.info(estimado)")

def _from_local_height():
    hf = os.environ.get("T3OS_HEIGHT_FILE")
    if not hf:
        return None
    try:
        h = int(float(open(hf).read().strip().split()[0]))
        if h > 0:
            return _from_height(h, "altura local(estimado)")
    except Exception:
        pass
    return None

def pulse(refresh_s=None, verbose=False):
    """Snapshot del ECG. Usa la cache si es reciente (default 300 s).
    Devuelve None si no hay red ni cache."""
    rs = os.environ.get("T3OS_ECG_REFRESH_S")
    try:
        refresh_s = float(rs) if rs else float(refresh_s if refresh_s is not None else 300)
    except Exception:
        refresh_s = 300.0
    c = _load_cache(refresh_s)
    if c:
        return c
    for fn in (_from_mempool, _from_blockchaininfo, _from_local_height):
        try:
            p = fn()
            if p and p.get("bloque") and p["bloque"] > 0:
                p["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                p["edad_s"] = 0
                _save_cache(p)
                return p
        except Exception as e:
            if verbose:
                print("[ecg] fallo %s -> %r" % (fn.__name__, e))
    c = _load_cache(10 ** 9)  # cache vieja mejor que nada
    if c:
        return c
    return None

def featurize(p):
    """Vector [4] normalizado para el gemelo:
    [progreso_epoch, desviacion del promedio, cambio estimado, bloques restantes]"""
    if not p:
        p = {}
    prog = float(p.get("progreso_pct", 0.0)) / 100.0
    prom = float(p.get("promedio_epoch_min", TARGET_MIN)) / TARGET_MIN - 1.0
    cam = max(-1.0, min(1.0, float(p.get("cambio_estimado_pct", 0.0)) / 10.0))
    res = float(p.get("bloques_restantes", EPOCH_LEN)) / EPOCH_LEN
    feats = [round(prog, 4), round(prom, 4), round(cam, 4), round(res, 4)]
    try:
        import numpy as np
        return np.array(feats, dtype=float)
    except Exception:
        return feats

def eta_str(p):
    """Tiempo estimado hasta el retarget: restantes * promedio."""
    try:
        mins = float(p["bloques_restantes"]) * float(p.get("promedio_epoch_min", 10.0))
        d = int(mins // 1440)
        h = int((mins % 1440) // 60)
        m = int(mins % 60)
        return ("%dd %02dh" % (d, h)) if d else ("%dh %02dm" % (h, m))
    except Exception:
        return "-"
T3OS_PY_ECG

cat > "$T3OS/gym/zero_counter.py" <<'T3OS_PY_ZERO'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - Contador de Ceros (0% de error)
======================================
Cuenta CUANTAS VECES el sistema alcanza 0% de error. Dos tipos:
kind='hw'   : Error Rate del hardware (lectura real del minero / bot)
kind='twin' : error de validacion del gemelo (prediccion clavada)
Cero exacto  : error <= T3OS_ZERO_EPS (default 1e-9, o sea 0.000000%)
Casi cero     : 0% < error < 0.01%  (se cuenta aparte)
Senal de aprendizaje para el gemelo: cada cero se anexa con su contexto
(frecuencia, voltaje, temperatura, bloque Bitcoin) a
gym/state/zero_reward.jsonl
asi el entrenamiento puede sembrar la busqueda con las configuraciones
que produjeron 0% de error.
Uso:
from gym.zero_counter import get_counter
zc = get_counter()
zc.observe('hw', 0.0, context={'f_mhz': 580, 'v_mv': 1350, 'temp_c': 47.2})
zc.summary()   # dict para status.json
zc.line()      # linea para el informe del bot
Nota: export T3OS_ZERO_EPS=0.001 si quieres contar <0.001% como cero.
"""
import json
import os
from datetime import datetime, timezone

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
STATE_DIR = os.path.join(T3OS_DIR, "gym", "state")
DEFAULT_PATH = os.path.join(STATE_DIR, "zero_counter.json")
REWARD_LOG = os.path.join(STATE_DIR, "zero_reward.jsonl")
_SINGLE = None

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class ZeroCounter(object):
    def __init__(self, path=None, threshold=None):
        self.path = path or DEFAULT_PATH
        eps = os.environ.get("T3OS_ZERO_EPS")
        if eps is not None:
            try:
                threshold = float(eps)
            except Exception:
                threshold = None
        self.threshold = float(threshold) if threshold is not None else 1e-9
        self.d = {
            "hw": 0, "twin": 0,
            "casi_cero_hw": 0, "casi_cero_twin": 0,
            "total_checks": 0, "racha": 0, "mejor_racha": 0,
            "ultimo_cero": None,
            "min_error_hw": None, "min_error_twin": None,
            "ultima_conf_cero": None,
            "history": [],
        }
        self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                old = json.load(f)
            if isinstance(old, dict):
                self.d.update(old)
        except Exception:
            pass
        self.d.setdefault("history", [])
        self.d.setdefault("hw", 0)
        self.d.setdefault("twin", 0)

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except Exception:
            pass

    def _log_reward(self, kind, err, ctx):
        try:
            os.makedirs(STATE_DIR, exist_ok=True)
            rec = {"ts": _now(), "kind": kind, "err": err, "ctx": ctx}
            with open(REWARD_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def observe(self, kind, error_pct, context=None):
        """Registra una medicion de error en %.
        Devuelve True si fue un CERO exacto (<= T3OS_ZERO_EPS)."""
        if error_pct is None:
            return False
        try:
            e = float(error_pct)
        except Exception:
            return False
        if e < 0 or e != e:  # negativo o NaN
            return False
        d = self.d
        k = kind if kind in ("hw", "twin") else "hw"
        d["total_checks"] = d.get("total_checks", 0) + 1
        mkey = "min_error_" + k
        if d.get(mkey) is None or e < d[mkey]:
            d[mkey] = e
        zero = e <= self.threshold
        if not zero and e < 0.01:
            d["casi_cero_" + k] = d.get("casi_cero_" + k, 0) + 1
        ctx = {}
        if isinstance(context, dict):
            for f in ("f_mhz", "v_mv", "temp_c", "vrm_c", "hashrate", "bloque"):
                if context.get(f) is not None:
                    ctx[f] = context[f]
        if zero:
            d[k] = d.get(k, 0) + 1
            d["racha"] = d.get("racha", 0) + 1
            d["mejor_racha"] = max(d.get("mejor_racha", 0), d["racha"])
            d["ultimo_cero"] = _now()
            d["ultima_conf_cero"] = ctx or None
            d["history"] = (d.get("history") or [])[-99:] + [
                {"ts": _now(), "kind": k, "err": e, "ctx": ctx}]
            self._log_reward(k, e, ctx)
        else:
            d["racha"] = 0
        self._save()
        return zero

    def summary(self):
        d = self.d
        return {
            "hw": d.get("hw", 0), "twin": d.get("twin", 0),
            "casi_cero_hw": d.get("casi_cero_hw", 0),
            "casi_cero_twin": d.get("casi_cero_twin", 0),
            "racha": d.get("racha", 0), "mejor_racha": d.get("mejor_racha", 0),
            "total_checks": d.get("total_checks", 0),
            "ultimo_cero": d.get("ultimo_cero"),
            "min_error_hw": d.get("min_error_hw"),
            "min_error_twin": d.get("min_error_twin"),
            "ultima_conf_cero": d.get("ultima_conf_cero"),
        }

    def line(self):
        s = self.summary()
        return ("Ceros 0%% -> HW: %d | Gemelo: %d | Racha: %d (mejor %d)"
                % (s["hw"], s["twin"], s["racha"], s["mejor_racha"]))

def get_counter():
    """Singleton con la ruta por defecto."""
    global _SINGLE
    if _SINGLE is None:
        _SINGLE = ZeroCounter()
    return _SINGLE
T3OS_PY_ZERO

cat > "$T3OS/gym/loop_main.py" <<'T3OS_PY_LOOP'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - BUCLE DEL GIMNASIO (el "Bucle")
======================================
Loop vivo que, cada ciclo (default 60 s):
1. Lee la ultima telemetria real del minero (jsonl/json autodetectado).
   - Registra el Error Rate en el CONTADOR DE CEROS (0% exactos).
   - Guarda la muestra normalizada en gym/state/samples_live.jsonl.
2. Entrena al gemelo EN LINEA (ridge recursivo con olvido):
   temp_siguiente = c1*temp_previa + c2*f_mhz + c0
   - Valida contra la lectura real siguiente -> precision % (EMA).
   - Cada error de validacion tambien va al contador de ceros ('twin').
   - Si existe gym/twin/thermal_ou.py, calcula p_overheat para el estado.
3. Consulta el ECG de Bitcoin (epoch de 2016 bloques):
   PROMEDIO EPOCH / CAMBIO ESTIMADO / BLOQUES RESTANTES
   - Guarda el vector ecg_feats para que el gemelo aprenda del
     mundo Bitcoin (cada muestra se guarda con su vector ECG).
4. Escribe el estado para el bot @T3OS:
   - gym/state/status.json (canonico)
   - fusion NO destructiva en los JSON de estado que el bot ya lee
   - heartbeat fresco en gym/state/heartbeat
   -> el informe del bot pasa de "Bucle INACTIVO" a ACTIVO.
CLI:
python3 gym/loop_main.py --once         # un solo ciclo (prueba)
python3 gym/loop_main.py --interval 60  # bucle continuo
Variables de entorno:
T3OS_LOOP_INTERVAL   segundos entre ciclos (default 60)
T3OS_SAMPLES         rutas de datos separadas por ':'
T3OS_ZERO_EPS        umbral de "cero" (default 1e-9)
T3OS_ECG_REFRESH_S   cache del ECG (default 300)
T3OS_HEIGHT_FILE     archivo con la altura de bloque que escribe el bot
"""
import argparse
import glob
import json
import os
import re
import signal
import time
from datetime import datetime, timezone

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
GYM_DIR = os.path.join(T3OS_DIR, "gym")
STATE_DIR = os.path.join(GYM_DIR, "state")
STATUS_PATH = os.path.join(STATE_DIR, "status.json")
SAMPLES_PATH = os.path.join(STATE_DIR, "samples_live.jsonl")
LAST_SEEN_PATH = os.path.join(STATE_DIR, "last_seen.json")
PID_PATH = os.path.join(STATE_DIR, "loop.pid")
HB_PATH = os.path.join(STATE_DIR, "heartbeat")
VERSION = "t3os-gym-loop-1.0"

try:
    import numpy as np
    HAS_NP = True
except Exception:
    HAS_NP = False

ALIVE = True

def _stop(sig, frm):
    global ALIVE
    ALIVE = False

def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _load_mod(path, modname):
    if not os.path.isfile(path):
        return None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(modname, path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    except Exception:
        return None

_ecg_m = _load_mod(os.path.join(GYM_DIR, "ecg_bitcoin.py"), "t3os_ecg")
_zc_m = _load_mod(os.path.join(GYM_DIR, "zero_counter.py"), "t3os_zero")

class OnlineTwin(object):
    """Gemelo termico en linea: temp_next = c1*temp_prev + c2*f_mhz + c0.
    Aprende en cada lectura nueva; da una precision en % real."""
    def __init__(self, lam=0.98):
        self.lam = lam
        self.n = 0
        if HAS_NP:
            self.P = np.eye(3) * 100.0
            self.w = np.array([0.0, 0.0, 45.0])

    def predict(self, temp_prev, f_mhz):
        if not HAS_NP:
            return None
        x = np.array([float(temp_prev), float(f_mhz), 1.0])
        return float(x @ self.w)

    def update(self, temp_prev, f_mhz, temp_now):
        """Devuelve el error a priori en grados C (antes de aprender)."""
        if not HAS_NP:
            return None
        x = np.array([float(temp_prev), float(f_mhz), 1.0])
        y = float(temp_now)
        err = float(abs(y - float(x @ self.w)))
        Px = self.P @ x
        denom = self.lam + float(x @ Px)
        if denom > 1e-9 and np.isfinite(denom):
            k = Px / denom
            self.w = self.w + k * (y - float(x @ self.w))
            self.P = (self.P - np.outer(k, Px)) / self.lam
            if not (np.isfinite(self.w).all() and np.isfinite(self.P).all()):
                self.__init__(self.lam)
        self.n += 1
        return err

SRC_PATTERNS = [
    os.path.join(T3OS_DIR, "gym", "data", "*.jsonl"),
    os.path.join(T3OS_DIR, "data", "*.jsonl"),
    os.path.join(T3OS_DIR, "gym", "data", "*.json"),
    os.path.join(T3OS_DIR, "data", "*.json"),
    os.path.join(T3OS_DIR, "gym", "*.jsonl"),
]
BOT_KEY_HINTS = ("muestras", "precision", "bucle", "gemelo", "gym", "t3os")
NEW_KEY_PREFIXES = ("bucle", "loop", "zero", "ecg", "heartbeat", "estado", "pid", "ciclos")

def find_sources():
    out = []
    env = os.environ.get("T3OS_SAMPLES")
    if env:
        out += [p for p in env.split(":") if os.path.isfile(p)]
    seen = set(out)
    for pat in SRC_PATTERNS:
        try:
            found = sorted(glob.glob(pat), key=os.path.getmtime, reverse=True)
        except Exception:
            found = []
        for p in found:
            rp = os.path.realpath(p)
            base = os.path.basename(p).lower()
            if rp in seen:
                continue
            if base.startswith(("samples_live", "ecg_cache", "zero_counter",
                                "zero_reward", "last_seen")) or base == "status.json":
                continue
            try:
                if os.path.getsize(p) > 20_000_000:
                    continue
            except Exception:
                continue
            seen.add(rp)
            out.append(p)
    return out[:6]

def last_record(path):
    try:
        if path.endswith(".json"):
            with open(path, encoding="utf-8", errors="replace") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
            if isinstance(d, list) and d:
                return d[-1]
            return None
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            back = min(size, 65536)
            f.seek(size - back)
            chunk = f.read().decode("utf-8", "replace")
            for line in reversed(chunk.strip().splitlines()):
                if line.strip():
                    try:
                        return json.loads(line)
                    except Exception:
                        continue
    except Exception:
        return None
    return None

def _norm_map(d):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            try:
                out[re.sub(r"[^a-z0-9]", "", str(k).lower())] = v
            except Exception:
                pass
    return out

def _gg(srcs, keys):
    for s in srcs:
        m = _norm_map(s)
        for k in keys:
            if k in m and m[k] is not None:
                try:
                    return float(m[k])
                except Exception:
                    pass
    return None

def extract(rec):
    """Saca (error_pct, temp_c, vrm_c, f_mhz, v_mv, hashrate, ts) de un
    registro real. Soporta el bloque unificado 'fisica' de EXP-084."""
    fis = rec.get("fisica") if isinstance(rec, dict) else None
    if not isinstance(fis, dict):
        fis = {}
    dat = rec.get("datos") if isinstance(rec, dict) else None
    if not isinstance(dat, dict):
        dat = {}
    srcs = [rec, fis, dat]
    out = {
        "error_pct": _gg(srcs, ("errorrate", "error", "errrate", "hasherrorrate",
                                "badshares", "tasaerror", "errorpct")),
        "temp_c": _gg(srcs, ("temp", "tempasic", "asictemp", "temperature",
                             "temperatura", "temasic")),
        "vrm_c": _gg(srcs, ("vrm", "tempvrm", "vrmtemp", "temperaturavrm")),
        "f_mhz": _gg(srcs, ("freq", "frequency", "freqmhz", "frecuencia")),
        "v_mv": _gg(srcs, ("voltage", "vmv", "voltagemv", "voltaje", "corevoltage")),
        "hashrate": _gg(srcs, ("hashrate", "hashs", "hashrateghs", "hashrateths")),
        "ts": None,
    }
    ts = None
    for s in srcs:
        m = _norm_map(s)
        for k in ("ts", "timestamp", "time", "fecha"):
            if k in m and m[k] is not None:
                ts = m[k]
                break
        if ts is not None:
            break
    if isinstance(ts, str):
        try:
            out["ts"] = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            try:
                out["ts"] = float(ts)
            except Exception:
                out["ts"] = None
    elif isinstance(ts, (int, float)):
        out["ts"] = float(ts)
    return out

def _read_json(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return json.load(f)
    except Exception:
        return None

def _is_our_file(fn):
    low = fn.lower()
    if low == "status.json":
        return True
    return low.startswith(("ecg_cache", "zero_counter", "samples_live",
                           "zero_reward", "last_seen"))

def bot_status_files():
    cands = []
    skip_dirs = {"venv", ".git", "__pycache__", "node_modules", "logs", "state"}
    for dirpath, dirnames, filenames in os.walk(T3OS_DIR):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for fn in filenames:
            low = fn.lower()
            if not low.endswith(".json"):
                continue
            if low in ("package.json", "package-lock.json"):
                continue
            if _is_our_file(fn):
                continue
            p = os.path.join(dirpath, fn)
            try:
                if os.path.getsize(p) > 2_000_000:
                    continue
            except Exception:
                continue
            d = _read_json(p)
            if isinstance(d, dict) and any(k in d for k in BOT_KEY_HINTS):
                cands.append(p)
    return sorted(cands)[:6]

def _atomic_json(path, obj):
    tmp = path + ".t3tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

def count_lines(p):
    try:
        with open(p, "rb") as f:
            return sum(1 for _ in f)
    except Exception:
        return 0

RT = {
    "ciclos": 0,
    "muestras": 0,
    "precision": None,
    "last_err_twin_c": None,
    "last_err_twin_pct": None,
    "last_src": None,
    "p_ov": None,
    "last_fv": (None, None),
    "ecg_last": None,
    "feats_last": None,
    "pending": None,
    "last_seen": {},
    "twin": None,
    "zc": None,
    "sources": [],
    "bot_files": [],
    "bot_files_ts": 0.0,
}

_ou_m = None

def _ou():
    global _ou_m
    if _ou_m is None:
        _ou_m = _load_mod(os.path.join(GYM_DIR, "twin", "thermal_ou.py"), "t3os_ou") or False
    return _ou_m or None

def p_overheat_safe(f, v):
    m = _ou()
    if not m or f is None or v is None:
        return None
    try:
        inst = m.ThermalOU()
    except Exception:
        return None
    try:
        val = inst.p_overheat(f, v, 120.0, 3600.0)
    except TypeError:
        try:
            val = inst.p_overheat(f, v)
        except Exception:
            return None
    except Exception:
        return None
    try:
        return round(float(val), 4)
    except Exception:
        return None

def write_status(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    _atomic_json(STATUS_PATH, st)
    merged = []
    for p in RT["bot_files"]:
        old = _read_json(p)
        if not isinstance(old, dict):
            continue
        m = dict(old)
        for k, v in st.items():
            if v is None:
                continue
            if k in old or k.startswith(NEW_KEY_PREFIXES):
                m[k] = v
        if m != old:
            try:
                _atomic_json(p, m)
                merged.append(os.path.relpath(p, T3OS_DIR))
            except Exception:
                pass
    return merged

def init_runtime(interval):
    os.makedirs(STATE_DIR, exist_ok=True)
    os.makedirs(os.path.join(GYM_DIR, "logs"), exist_ok=True)
    RT["twin"] = OnlineTwin() if HAS_NP else None
    if _zc_m:
        RT["zc"] = _zc_m.get_counter()
    RT["sources"] = find_sources()
    base = count_lines(SAMPLES_PATH)
    for p in [STATUS_PATH] + bot_status_files():
        d = _read_json(p)
        if isinstance(d, dict):
            try:
                base = max(base, int(d.get("muestras") or 0))
            except Exception:
                pass
    RT["muestras"] = base
    prev = _read_json(STATUS_PATH)
    if isinstance(prev, dict) and prev.get("precision") is not None:
        try:
            RT["precision"] = float(prev["precision"])
        except Exception:
            pass
    RT["bot_files"] = bot_status_files()
    RT["bot_files_ts"] = time.time()
    ls = _read_json(LAST_SEEN_PATH)
    if isinstance(ls, dict):
        RT["last_seen"] = {str(k): v for k, v in ls.items()}

def _save_last_seen():
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        _atomic_json(LAST_SEEN_PATH, {os.path.realpath(k): v
                                      for k, v in RT["last_seen"].items()})
    except Exception:
        pass

def run_cycle(interval):
    RT["ciclos"] += 1
    now = time.time()
    errores = []
    new = None
    src_used = None
    for p in RT["sources"]:
        rec = last_record(p)
        if not isinstance(rec, dict):
            continue
        try:
            e = extract(rec)
        except Exception:
            continue
        ts = e.get("ts") or os.path.getmtime(p)
        if RT["last_seen"].get(p) == ts:
            continue
        RT["last_seen"][p] = ts
        new, src_used = e, os.path.basename(p)
        break
    if src_used:
        RT["last_src"] = src_used
    p_ecg = None
    if _ecg_m:
        try:
            p_ecg = _ecg_m.pulse()
        except Exception:
            p_ecg = None
    if p_ecg:
        RT["ecg_last"] = p_ecg
    feats = None
    if _ecg_m:
        try:
            f = _ecg_m.featurize(RT["ecg_last"])
            feats = f.tolist() if hasattr(f, "tolist") else list(f)
        except Exception:
            feats = None
    if feats:
        RT["feats_last"] = feats
    err_hw_txt = None
    if new is not None:
        rec_out = {
            "ts": _now_iso(),
            "f_mhz": new.get("f_mhz"), "v_mv": new.get("v_mv"),
            "temp_c": new.get("temp_c"), "vrm_c": new.get("vrm_c"),
            "hashrate": new.get("hashrate"), "error_pct": new.get("error_pct"),
            "ecg_feats": feats, "fuente": src_used,
        }
        try:
            os.makedirs(STATE_DIR, exist_ok=True)
            with open(SAMPLES_PATH, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec_out, ensure_ascii=False) + "\n")
            RT["muestras"] += 1
        except Exception as ex:
            errores.append("sample:" + repr(ex))
        if RT["zc"] and new.get("error_pct") is not None:
            ctx = {
                "f_mhz": new.get("f_mhz"), "v_mv": new.get("v_mv"),
                "temp_c": new.get("temp_c"), "vrm_c": new.get("vrm_c"),
                "hashrate": new.get("hashrate"),
                "bloque": (RT["ecg_last"] or {}).get("bloque"),
            }
            try:
                RT["zc"].observe("hw", new["error_pct"], context=ctx)
            except Exception as ex:
                errores.append("zc_hw:" + repr(ex))
        if RT["twin"] is not None and new.get("temp_c") is not None and new.get("f_mhz") is not None:
            pend = RT["pending"]
            if pend is not None:
                err = RT["twin"].update(pend[0], pend[1], new["temp_c"])
                if err is not None:
                    RT["last_err_twin_c"] = err
                    if new["temp_c"] > 0:
                        err_pct = 100.0 * err / new["temp_c"]
                        RT["last_err_twin_pct"] = err_pct
                        if RT["zc"]:
                            try:
                                RT["zc"].observe("twin", err_pct, context={
                                    "f_mhz": new["f_mhz"], "temp_c": new["temp_c"]})
                            except Exception:
                                pass
                        prec = max(0.0, 100.0 - err_pct)
                        RT["precision"] = (prec if RT["precision"] is None
                                           else 0.7 * RT["precision"] + 0.3 * prec)
            RT["pending"] = (new["temp_c"], new["f_mhz"])
            RT["last_fv"] = (new.get("f_mhz"), new.get("v_mv"))
            RT["p_ov"] = p_overheat_safe(new.get("f_mhz"), new.get("v_mv"))
            err_hw_txt = new.get("error_pct")
    zsum = RT["zc"].summary() if RT["zc"] else {}
    st = {
        "version": VERSION,
        "ts": _now_iso(), "updated": _now_iso(), "updated_epoch": int(now),
        "heartbeat": _now_iso(),
        "bucle": "ACTIVO", "estado": "ACTIVO",
        "bucle_activo": True, "loop_active": True,
        "pid": os.getpid(), "ciclos": RT["ciclos"], "intervalo_s": interval,
        "muestras": RT["muestras"],
        "precision": round(RT["precision"], 2) if RT["precision"] is not None else None,
        "ultimo_error_gemelo_pct": (round(RT["last_err_twin_pct"], 4)
                                    if RT["last_err_twin_pct"] is not None else None),
        "p_overheat": RT["p_ov"],
        "fuente_datos": RT["last_src"],
        "zero": zsum,
        "ecg": RT["ecg_last"],
        "ecg_feats": RT["feats_last"],
        "twin": {
            "tipo": "ridge-online AR(1) temp = c1*temp + c2*f + c0",
            "n": RT["twin"].n if RT["twin"] else 0,
            "w": ([round(float(x), 5) for x in RT["twin"].w.tolist()]
                  if RT["twin"] else None),
        },
        "errores_ciclo": errores or None,
    }
    merged = write_status(st)
    try:
        with open(HB_PATH, "a"):
            pass
        os.utime(HB_PATH, None)
    except Exception:
        pass
    _save_last_seen()
    if now - RT["bot_files_ts"] > 1800:
        RT["bot_files"] = bot_status_files()
        RT["bot_files_ts"] = now
    z = zsum
    ecg_txt = "-"
    if RT["ecg_last"]:
        ecg_txt = "#%s cambio=%s%% rest=%s" % (
            RT["ecg_last"].get("bloque"),
            RT["ecg_last"].get("cambio_estimado_pct"),
            RT["ecg_last"].get("bloques_restantes"))
    prec_txt = ("%.2f" % RT["precision"]) if RT["precision"] is not None else "-"
    print("[%s] ciclo=%d nueva=%s muestras=%d prec=%s%% errHW=%s ceros(HW/T)=%d/%d ecg=%s merge=%s" % (
        _now_iso(), RT["ciclos"], "si" if new else "no", RT["muestras"], prec_txt,
        err_hw_txt, z.get("hw", 0), z.get("twin", 0),
        ecg_txt, ",".join(merged) if merged else "-"), flush=True)

def main():
    global ALIVE
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    ap = argparse.ArgumentParser(description="T3OS - Bucle del gimnasio")
    ap.add_argument("--once", action="store_true", help="ejecuta un solo ciclo y sale")
    ap.add_argument("--interval", type=float, default=None, help="segundos entre ciclos")
    args = ap.parse_args()
    interval = args.interval or float(os.environ.get("T3OS_LOOP_INTERVAL", "60"))
    init_runtime(interval)
    if not args.once:
        with open(PID_PATH, "w") as f:
            f.write(str(os.getpid()))
        print("=== %s | pid=%d | intervalo=%.0fs ===" % (VERSION, os.getpid(), interval), flush=True)
        print("    fuentes: %s" % ([os.path.basename(p) for p in RT["sources"]] or "(sin datos todavia)"), flush=True)
        print("    json del bot que se actualizan: %s" % (
            [os.path.basename(p) for p in RT["bot_files"]] or "(no encontrados)"), flush=True)
    try:
        if args.once:
            run_cycle(interval)
            print("OK --once -> " + STATUS_PATH, flush=True)
            return
        while ALIVE:
            t0 = time.time()
            try:
                run_cycle(interval)
            except Exception as ex:
                print("[%s] ERROR ciclo: %r" % (_now_iso(), ex), flush=True)
            time.sleep(max(5.0, interval - (time.time() - t0)))
    finally:
        if not args.once:
            try:
                st = _read_json(STATUS_PATH) or {}
                st.update({
                    "bucle": "INACTIVO", "estado": "INACTIVO",
                    "bucle_activo": False, "loop_active": False,
                    "ts": _now_iso(), "updated": _now_iso(),
                    "updated_epoch": int(time.time()),
                })
                write_status(st)
            except Exception:
                pass
            try:
                os.remove(PID_PATH)
            except Exception:
                pass

if __name__ == "__main__":
    main()
T3OS_PY_LOOP

cat > "$T3OS/gym/bot_sections.py" <<'T3OS_PY_SECT'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - Secciones listas para el informe del bot @T3OS
=====================================================
Uso dentro del bot:
from gym.bot_sections import seccion_ecg, linea_gym_extra
...
msg += linea_gym_extra()   # estado REAL del Bucle + contador de ceros
msg += seccion_ecg()       # nueva seccion [8] BITCOIN ECG
Prueba rapida sin tocar el bot:
python3 gym/bot_sections.py
El parche automatico (gym/patch_bot_t3os.py) inserta esto por ti.
"""
import json
import os
import time

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
STATUS_PATH = os.path.join(T3OS_DIR, "gym", "state", "status.json")
_HERE = os.path.dirname(os.path.abspath(__file__))

def _load_mod(fname, modname):
    import importlib.util
    p = os.path.join(_HERE, fname)
    if not os.path.isfile(p):
        return None
    try:
        spec = importlib.util.spec_from_file_location(modname, p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    except Exception:
        return None

_ecg = _load_mod("ecg_bitcoin.py", "t3os_sect_ecg")

def _read_status():
    try:
        with open(STATUS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _fmt(x, suf="", nd=2):
    try:
        return f"{float(x):.{nd}f}{suf}"
    except Exception:
        return "-"

def _sgn(x, suf="%", nd=2):
    try:
        return f"{float(x):+.{nd}f}{suf}"
    except Exception:
        return "-"

def _loop_vivo(st):
    pid = st.get("pid")
    if not (isinstance(pid, int) and pid > 0):
        return False
    try:
        os.kill(pid, 0)
    except Exception:
        return False
    ue = st.get("updated_epoch")
    if isinstance(ue, (int, float)) and (time.time() - float(ue)) > 600:
        return False
    return True

def linea_gym_extra():
    st = _read_status()
    iv = st.get("intervalo_s", 60)
    try:
        iv = int(iv)
    except Exception:
        iv = 60
    if _loop_vivo(st):
        base = "🟢 Bucle: ACTIVO (pid %s, ciclo %s, cada %ds)" % (
            st.get("pid", "?"), st.get("ciclos", "?"), iv)
    else:
        base = "🔴 Bucle: INACTIVO ⚠️ arranca con: bash gym/run_gym_loop.sh"
    z = st.get("zero") or {}
    return ("\n%s | 🎯 Ceros 0%% 🎯 HW: %s · Gemelo: %s | Racha: %s (mejor %s)"
            % (base, z.get("hw", 0), z.get("twin", 0),
               z.get("racha", 0), z.get("mejor_racha", 0)))

def seccion_ecg():
    p = None
    if _ecg:
        try:
            p = _ecg.pulse()
        except Exception:
            p = None
    if not p:
        return ("\n📊 [8] BITCOIN ECG 📊 MONITOR EN VIVO\n"
                "⚠️ Sin datos de red ahora mismo (el bucle reintenta cada ciclo)")
    blq = p.get("bloque")
    try:
        ep = int(blq) // 2016 + 1
    except Exception:
        ep = "-"
    fb = None
    try:
        f = _ecg.featurize(p)
        fb = [round(float(x), 3) for x in (f.tolist() if hasattr(f, "tolist") else list(f))]
    except Exception:
        fb = None
    return "\n".join([
        "\n📊 [8] BITCOIN ECG 📊 MONITOR EN VIVO",
        "⏱️ Epoch #%s · Bloque #%s · progreso: %s%%" % (ep, blq, _fmt(p.get("progreso_pct"))),
        "⏱️ PROMEDIO EPOCH: %s min/bloque" % _fmt(p.get("promedio_epoch_min")),
        "📈 CAMBIO ESTIMADO: %s (dificultad al retarget)" % _sgn(p.get("cambio_estimado_pct")),
        "📦 BLOQUES RESTANTES: %s (~%s)" % (p.get("bloques_restantes", "-"),
                                            _ecg.eta_str(p) if _ecg else "-"),
        "🧠 Gemelo 🧠 ECG feats: %s · fuente: %s" % (fb, p.get("fuente", "-")),
    ])

if __name__ == "__main__":
    print(linea_gym_extra())
    print(seccion_ecg())
T3OS_PY_SECT

cat > "$T3OS/gym/patch_bot_t3os.py" <<'T3OS_PY_PATCH'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - Parchea el bot @T3OS para anadir al informe:
- linea de estado REAL del Bucle + Contador de Ceros
- nueva seccion [8] BITCOIN ECG (Monitor en Vivo)
Como funciona (seguro e idempotente):
1. Localiza el archivo del bot por sus textos caracteristicos
   ("Muestras acumuladas", "GIMNASIO", "LATENCY", ...).
2. Hace backup automatico:  <bot>.py.bak-ecg-<fecha>
3. Inserta el import de gym/bot_sections.py (cargado por ruta, sin
   depender de packages) y anhade las secciones justo antes del
   return del informe.
4. Verifica con py_compile; si algo no encaja, RESTAURA el backup y
   te imprime las instrucciones manuales.
Revertir:  python3 gym/patch_bot_t3os.py --undo
Despues del parche, REINICIA el bot (Ctrl+C y vuelve a lanzarlo).
"""
import os
import re
import shutil
import sys
import time

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
MARKERS = ["Muestras acumuladas", "GIMNASIO", "LATENCY", "Bucle", "INACTIVO",
           "HARDWARE", "telegram", "mempool"]
SKIP_DIRS = {"venv", ".git", "__pycache__", "node_modules", "gym"}
IMPORT_BLOCK = """# === T3OS ECG patch v1 (auto) ===
import os as _os_t3
import importlib.util as _ilu_t3
try:
    _sp_t3 = _ilu_t3.spec_from_file_location(
        "t3os_bot_sections", _os_t3.path.expanduser("~/T3OS/gym/bot_sections.py"))
    _m_t3 = _ilu_t3.module_from_spec(_sp_t3)
    _sp_t3.loader.exec_module(_m_t3)
    seccion_ecg = _m_t3.seccion_ecg
    linea_gym_extra = _m_t3.linea_gym_extra
except Exception:
    seccion_ecg = None
    linea_gym_extra = None
# === fin T3OS ECG patch ===
"""

def find_bot_file():
    best, score = None, 0
    for dirpath, dirnames, filenames in os.walk(T3OS_DIR):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    src = f.read()
            except Exception:
                continue
            s = sum(1 for m in MARKERS if m in src)
            if s > score:
                best, score = p, s
    if score < 2:
        home = os.path.expanduser("~")
        for fn in sorted(os.listdir(home)):
            if not fn.endswith(".py"):
                continue
            p = os.path.join(home, fn)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    src = f.read()
            except Exception:
                continue
            s = sum(1 for m in MARKERS if m in src)
            if s >= 3 and s > score:
                best, score = p, s
    return best, score

def _func_range(lines, marker_idx):
    start = None
    for i in range(marker_idx, -1, -1):
        if re.match(r"\s*def\s+\w+\s*\(", lines[i]):
            start = i
            break
    if start is None:
        return None
    base = len(re.match(r"\s*", lines[start]).group(0).replace("\t", "    "))
    end = len(lines)
    for i in range(start + 1, len(lines)):
        l = lines[i]
        if l.strip() == "":
            continue
        ind = len(l.replace("\t", "    ")) - len(l.replace("\t", "    ").lstrip())
        if ind <= base:
            end = i
            break
    return start, end

def print_manual(path, lines, idx):
    print()
    print("  NO SE PUDO INSERTAR AUTOMATICAMENTE (el backup quedo intacto).")
    print("  Hazlo a mano en 30 segundos:")
    print("    1) abre %s" % path)
    print("    2) pega este bloque arriba, junto a los otros imports:")
    print("       " + "\n".join(IMPORT_BLOCK.strip().splitlines()[:3]) + " ...")
    print("    3) busca la linea donde se arma/envia el informe (%s):" % ("linea %d" % (idx + 1) if idx is not None else "ver abajo"))
    lo = max(0, (idx or 0) - 3)
    hi = min(len(lines), (idx or 0) + 4)
    for i in range(lo, hi):
        print("       %5d | %s" % (i + 1, lines[i].rstrip()))
    print("    4) justo antes de ese return/send_message, pega:")
    print("         try:")
    print("             informe = informe + linea_gym_extra() + seccion_ecg()")
    print("         except Exception:")
    print("             pass")
    print("       (cambia 'informe' por el nombre real de la variable)")
    print("    5) reinicia el bot")

def patch(path):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if "T3OS ECG patch" in src:
        print("  El bot ya estaba parcheado (nada que hacer).")
        return True
    bak = path + ".bak-ecg-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(path, bak)
    print("  backup: %s" % os.path.basename(bak))
    lines = src.splitlines(True)
    last_imp = 0
    for i, l in enumerate(lines[:80]):
        if re.match(r"\s*(import |from )", l):
            last_imp = i
    lines.insert(last_imp + 1, IMPORT_BLOCK)
    idx = None
    for i, l in enumerate(lines):
        if "Muestras acumuladas" in l:
            idx = i
            break
    if idx is None:
        for i, l in enumerate(lines):
            if "GIMNASIO" in l:
                idx = i
                break
    ok = False
    if idx is not None:
        fr = _func_range(lines, idx)
        if fr:
            start, end = fr
            target = None
            for i in range(end - 1, start, -1):
                m = re.match(r"(\s*)return\s+(.+?)\s*$", lines[i])
                if not m:
                    continue
                arg = m.group(2)
                if arg.startswith(("\"", "'", "f\"", "f'")):
                    continue
                mj = re.match(r"['\"]\\\\?n['\"]\.join\((\w+)\)", arg) or \
                     re.match(r"['\"]\n['\"]\.join\((\w+)\)", arg)
                if mj:
                    target = (i, "join", mj.group(1), m.group(1))
                    break
                if re.fullmatch(r"\w+", arg):
                    target = (i, "var", arg, m.group(1))
                    break
            if target:
                i, modo, var, indent = target
                if modo == "join":
                    ins = ("%stry:\n"
                           "%s    %s.append(linea_gym_extra())\n"
                           "%s    %s.append(seccion_ecg())\n"
                           "%sexcept Exception:\n"
                           "%s    pass\n") % (indent, indent, var, indent, var, indent, indent)
                else:
                    ins = ("%stry:\n"
                           "%s    %s = %s + linea_gym_extra() + seccion_ecg()\n"
                           "%sexcept Exception:\n"
                           "%s    pass\n") % (indent, indent, var, var, indent, indent)
                lines.insert(i, ins)
                ok = True
                print("  insertado antes de 'return %s' (linea ~%d)" % (var, i + 1))
    new_src = "".join(lines)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_src)
    try:
        import py_compile
        py_compile.compile(path, doraise=True)
        print("  py_compile: OK")
        return True
    except Exception as e:
        print("  py_compile FALLO: %r -> restaurando backup" % e)
        shutil.copy2(bak, path)
        print_manual(path, src.splitlines(True), idx)
        return False

def undo(path):
    baks = sorted(f for f in os.listdir(os.path.dirname(path) or ".")
                  if f.startswith(os.path.basename(path) + ".bak-ecg-"))
    if not baks:
        print("  no hay backups de este parche")
        return
    latest = os.path.join(os.path.dirname(path), baks[-1])
    shutil.copy2(latest, path)
    print("  restaurado desde %s (reinicia el bot)" % baks[-1])

def main():
    args = sys.argv[1:]
    path, score = find_bot_file()
    if not path:
        print("  No encontre el archivo del bot en ~/T3OS ni en ~/.")
        print("  Ejecuta en la carpeta del bot: python3 ~/T3OS/gym/patch_bot_t3os.py")
        return
    print("  bot detectado: %s (marcadores: %d)" % (path, score))
    if "--undo" in args:
        undo(path)
        return
    if patch(path):
        print("  LISTO. Reinicia el bot para que cargue el parche.")
        print("  Al informe se le anade: linea de Bucle+Ceros y seccion [8] BITCOIN ECG.")

if __name__ == "__main__":
    print("== T3OS patch bot ==")
    main()
T3OS_PY_PATCH

cat > "$T3OS/gym/diagnose_bot.py" <<'T3OS_PY_DIAG'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - Diagnostico: por que el bot sigue mostrando "Bucle INACTIVO"?
====================================================================
Comprueba, en orden:
1. Si el Bucle esta vivo (pid + heartbeat fresco).
2. El estado real que escribe el bucle (gym/state/status.json).
3. Los JSON del bot que el bucle ya actualiza en cada ciclo.
4. Las lineas del bot que deciden INACTIVO/ACTIVO y de donde sacan el dato.
Uso:  python3 gym/diagnose_bot.py
"""
import json
import os
import re
import time

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
STATE_DIR = os.path.join(T3OS_DIR, "gym", "state")
STATUS_PATH = os.path.join(STATE_DIR, "status.json")
PID_PATH = os.path.join(STATE_DIR, "loop.pid")
HB_PATH = os.path.join(STATE_DIR, "heartbeat")

def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return json.load(f)
    except Exception:
        return None

def main():
    print("== T3OS diagnostico del Bucle ==")
    vivo, pid = False, None
    try:
        pid = int(open(PID_PATH).read().strip())
        os.kill(pid, 0)
        vivo = True
    except Exception:
        pass
    hb_age = None
    try:
        hb_age = int(time.time() - os.path.getmtime(HB_PATH))
    except Exception:
        pass
    print("[1] Bucle: %s (pid=%s, heartbeat hace %ss)"
          % ("ACTIVO" if vivo else "MUERTO", pid, hb_age if hb_age is not None else "?"))
    if not vivo:
        print("    -> arranca con:  nohup bash ~/T3OS/gym/run_gym_loop.sh >/dev/null 2>&1 &")
        print("       (y el guardian del cron lo revive cada 5 min)")
    st = _read(STATUS_PATH) or {}
    print("[2] status.json: bucle=%s muestras=%s precision=%s ceros(HW/T)=%s/%s" % (
        st.get("bucle"), st.get("muestras"), st.get("precision"),
        (st.get("zero") or {}).get("hw"), (st.get("zero") or {}).get("twin")))
    ecg = st.get("ecg") or {}
    if ecg:
        print("    ecg: bloque #%s | cambio %s%% | restantes %s (fuente: %s)" % (
            ecg.get("bloque"), ecg.get("cambio_estimado_pct"),
            ecg.get("bloques_restantes"), ecg.get("fuente")))
    cands = []
    for dirpath, dirnames, filenames in os.walk(T3OS_DIR):
        dirnames[:] = [d for d in dirnames if d not in ("venv", ".git", "__pycache__", "node_modules", "logs", "state")]
        for fn in filenames:
            if not fn.lower().endswith(".json"):
                continue
            low = fn.lower()
            if low == "status.json" or low.startswith(("ecg_cache", "zero_counter",
                                                       "samples_live", "zero_reward", "last_seen")):
                continue
            p = os.path.join(dirpath, fn)
            d = _read(p)
            if isinstance(d, dict) and any(k in d for k in ("muestras", "precision", "bucle", "gemelo", "gym", "t3os")):
                cands.append(p)
    print("[3] JSON del bot que el bucle actualiza: %s" % (
        [os.path.relpath(p, T3OS_DIR) for p in sorted(cands)[:6]] or "(ninguno encontrado)"))
    for p in sorted(cands)[:6]:
        d = _read(p) or {}
        if "bucle_activo" in d:
            print("    %s -> bucle_activo=%s bucle=%s" % (
                os.path.relpath(p, T3OS_DIR), d.get("bucle_activo"), d.get("bucle")))
    bot = None
    best, score = None, 0
    for dirpath, dirnames, filenames in os.walk(T3OS_DIR):
        dirnames[:] = [d for d in dirnames if d not in ("venv", ".git", "__pycache__", "node_modules", "gym")]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                src = open(p, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            s = sum(1 for m in ("Muestras acumuladas", "GIMNASIO", "LATENCY", "INACTIVO") if m in src)
            if s > score:
                best, score = p, s
    if best and score >= 2:
        bot = best
    if bot:
        print("[4] bot: %s" % os.path.relpath(bot, T3OS_DIR))
        hits = 0
        with open(bot, encoding="utf-8", errors="replace") as f:
            for i, l in enumerate(f, 1):
                if re.search(r"INACTIVO|ACTIVO|bucle|Bucle", l):
                    print("    %5d | %s" % (i, l.rstrip()[:110]))
                    hits += 1
                    if hits >= 12:
                        break
        print("    -> si alguna linea lee una clave tipo st['bucle...'] / status.get('bucle...'),")
        print("       esa clave ya la escribe el Bucle en los JSON del punto [3].")
        print("       Si la linea es un calculo propio del bot, el parche (patch_bot_t3os.py)")
        print("       anade la linea real 'Bucle: ACTIVO' al final del informe igualmente.")
    else:
        print("[4] no encontre el .py del bot (si vive fuera de ~/T3OS, pasame la ruta)")

if __name__ == "__main__":
    main()
T3OS_PY_DIAG

cat > "$T3OS/gym/run_gym_loop.sh" <<'T3OS_SH_RUN'
#!/usr/bin/env bash
# T3OS - Lanzador del Bucle del gimnasio (idempotente)
# Uso:   nohup gym/run_gym_loop.sh >/dev/null 2>&1 &
# Si ya hay un bucle vivo, no arranca otro.
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.." || exit 1
mkdir -p gym/logs gym/state
PIDF="gym/state/loop.pid"
if [ -f "$PIDF" ]; then
    OPID="$(cat "$PIDF" 2>/dev/null)"
    if [ -n "$OPID" ] && kill -0 "$OPID" 2>/dev/null; then
        echo "Bucle ya activo (pid $OPID)"
        exit 0
    fi
fi
PY="$PWD/venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3)"
echo "[$(date '+%F %T')] lanzando bucle con $PY"
exec "$PY" -u gym/loop_main.py >> gym/logs/gym_loop.log 2>&1
T3OS_SH_RUN

cat > "$T3OS/gym/loop_guard.sh" <<'T3OS_SH_GUARD'
#!/usr/bin/env bash
# T3OS - Guardian del Bucle (cron cada 5 min)
# Revive el bucle si murio, o lo reinicia si se colgo (heartbeat > 400 s).
cd "$HOME/T3OS" 2>/dev/null || exit 0
PIDF="$HOME/T3OS/gym/state/loop.pid"
HB="$HOME/T3OS/gym/state/heartbeat"
alive=0
P=""
if [ -f "$PIDF" ]; then
    P="$(cat "$PIDF" 2>/dev/null)"
    [ -n "$P" ] && kill -0 "$P" 2>/dev/null && alive=1
fi
AGE=999999
if [ -f "$HB" ]; then
    AGE=$(( $(date +%s) - $(stat -c %Y "$HB" 2>/dev/null || echo 0) ))
fi
if [ "$alive" = "1" ] && [ "$AGE" -gt 400 ]; then
    echo "[$(date '+%F %T')] heartbeat viejo (${AGE}s) -> reinicio forzado de pid $P"
    kill "$P" 2>/dev/null
    sleep 2
    kill -9 "$P" 2>/dev/null
    alive=0
fi
if [ "$alive" = "0" ]; then
    echo "[$(date '+%F %T')] bucle no esta corriendo -> reviviendo"
    nohup bash "$HOME/T3OS/gym/run_gym_loop.sh" >/dev/null 2>&1 &
fi
T3OS_SH_GUARD

chmod +x gym/run_gym_loop.sh gym/loop_guard.sh 2>/dev/null

echo
echo "==> [1/6] compilando modulos..."
"$PY" -m py_compile gym/ecg_bitcoin.py gym/zero_counter.py gym/loop_main.py \
    gym/bot_sections.py gym/patch_bot_t3os.py gym/diagnose_bot.py \
    && echo "    OK" || { echo "    ERROR de sintaxis"; exit 1; }

echo "==> [2/6] ciclo de prueba del bucle (--once)..."
"$PY" gym/loop_main.py --once || echo "    (aviso: el ciclo de prueba fallo, sigue; el bucle lo reintentara)"

echo "==> [3/6] vista previa de las secciones nuevas del bot..."
"$PY" gym/bot_sections.py || true

echo "==> [4/6] parcheando el bot @T3OS (backup automatico, revertible)..."
"$PY" gym/patch_bot_t3os.py || true

echo "==> [5/6] verificando la importacion que hara el bot..."
"$PY" - <<'PY_CHECK'
import importlib.util, os
p = os.path.expanduser("~/T3OS/gym/bot_sections.py")
spec = importlib.util.spec_from_file_location("t3os_check", p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
s1 = (m.linea_gym_extra() or "").strip()
s2 = [l for l in (m.seccion_ecg() or "").splitlines() if l.strip()]
print("    linea_gym_extra() ->", s1)
print("    seccion_ecg()     ->", s2[0] if s2 else "(vacio)")
print("                        ", s2[1] if len(s2) > 1 else "")
print("                        ", s2[2] if len(s2) > 2 else "")
print("                        ", s2[3] if len(s2) > 3 else "")
print("                        ", s2[4] if len(s2) > 4 else "")
PY_CHECK

echo "==> [6/6] arrancando el Bucle..."
nohup bash "$T3OS/gym/run_gym_loop.sh" >/dev/null 2>&1 &
disown 2>/dev/null || true
sleep 4
if [ -f "$T3OS/gym/state/loop.pid" ] && kill -0 "$(cat "$T3OS/gym/state/loop.pid" 2>/dev/null)" 2>/dev/null; then
    echo "    Bucle ACTIVO (pid $(cat "$T3OS/gym/state/loop.pid"))"
else
    echo "    (aviso: aun no responde; el guardian del cron lo revivira en <=5 min)"
fi
tail -n 6 gym/logs/gym_loop.log 2>/dev/null || true

echo
if crontab -l 2>/dev/null | grep -q "loop_guard.sh"; then
    echo "cron: loop_guard.sh ya esta en el crontab (revive el bucle cada 5 min)"
else
    echo "cron: NO instalado; instalalo con:"
    echo "  (crontab -l 2>/dev/null; echo '*/5 * * * * /bin/bash \$HOME/T3OS/gym/loop_guard.sh >> \$HOME/T3OS/gym/logs/loop_guard.log 2>&1') | crontab - && sudo service cron start"
fi

if [ -f .gitignore ] && ! grep -q "gym/state/" .gitignore 2>/dev/null; then
    printf "\ngym/state/\n" >> .gitignore
fi

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git add gym/ecg_bitcoin.py gym/zero_counter.py gym/loop_main.py gym/bot_sections.py \
        gym/patch_bot_t3os.py gym/diagnose_bot.py gym/run_gym_loop.sh gym/loop_guard.sh \
        .gitignore 2>/dev/null
    if git diff --cached --quiet 2>/dev/null; then
        echo "git: nada nuevo que confirmar"
    else
        git commit -m "gym: Bucle activo + contador de ceros 0% + Bitcoin ECG (bot+gemelo)" >/dev/null 2>&1 \
            && echo "git: commit OK" || echo "git: commit fallo (revisa permisos)"
        git push -u origin HEAD 2>/dev/null && echo "git: push OK" || echo "git: push pendiente (luego: git push)"
    fi
fi

echo
echo "== LISTO =="
echo "  Bucle:        gym/run_gym_loop.sh   (guardian por cron cada 5 min)"
echo "  Estado vivo:  gym/state/status.json -> el bot pasa a 'Bucle ACTIVO'"
echo "  Ceros 0%:     gym/state/zero_counter.json + zero_reward.jsonl (aprendizaje)"
echo "  ECG Bitcoin:  gym/state/ecg_cache.json (mempool.space, cache 5 min)"
echo
echo "Si el bot todavia muestra INACTIVO:   $PY gym/diagnose_bot.py"
echo "Revertir el parche del bot:           $PY gym/patch_bot_t3os.py --undo"
