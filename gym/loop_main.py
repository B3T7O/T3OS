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

# ------------------------------------------------------------------ #
#  Gemelo en linea (ridge recursivo con olvido)                       #
# ------------------------------------------------------------------ #


class OnlineTwin(object):
    """Gemelo termico en linea: temp_next = c1*temp_prev + c2*f_mhz + c0.
    Aprende en cada lectura nueva; da una precision en % real."""

    def __init__(self, lam=0.98):
        self.lam = lam
        self.n = 0
        if HAS_NP:
            self.P = np.eye(3) * 100.0
            self.w = np.array([0.0, 0.0, 45.0])  # [c1, c2, c0]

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
                return err
            self.n += 1
        return err


# ------------------------------------------------------------------ #
#  Descubrimiento de datos reales y de los JSON del bot               #
# ------------------------------------------------------------------ #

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
    """Solo excluye los archivos EXACTOS del bucle (no por substring,
    para no dejar fuera p.ej. gym_status.json del bot)."""
    low = fn.lower()
    if low == "status.json":
        return True
    return low.startswith(("ecg_cache", "zero_counter", "samples_live",
                           "zero_reward", "last_seen"))


def bot_status_files():
    """JSON de estado que ya lee el bot (por claves conocidas)."""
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


# ------------------------------------------------------------------ #
#  Estado runtime del bucle                                          #
# ------------------------------------------------------------------ #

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
    "pending": None,          # (temp_prev, f_mhz) esperando la lectura siguiente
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
    """Escribe el estado canonico y lo fusiona (sin destruir) en los
    JSON que el bot ya lee. Devuelve la lista de archivos actualizados."""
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
                continue  # nunca pisar un dato real del bot con null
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
    # muestras: no retroceder respecto a lo que ya mostraba el bot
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
    # evitar re-ingestar la ultima lectura al reiniciar el proceso
    # (evita doble conteo de muestras y de ceros)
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

    # --- 1) telemetria nueva ----------------------------------------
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

    # --- 2) ECG de Bitcoin ------------------------------------------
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

    # --- 3) ingesta + gemelo + contador de ceros --------------------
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

        # contador de ceros (hardware) -> señal de aprendizaje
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

        # gemelo: valida la prediccion pendiente contra la lectura real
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

    # --- 4) estado para el bot --------------------------------------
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

    # heartbeat
    try:
        with open(HB_PATH, "a"):
            pass
        os.utime(HB_PATH, None)
    except Exception:
        pass

    _save_last_seen()

    # refrescar la lista de JSON del bot cada 30 min
    if now - RT["bot_files_ts"] > 1800:
        RT["bot_files"] = bot_status_files()
        RT["bot_files_ts"] = now

    # --- log ---------------------------------------------------------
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
