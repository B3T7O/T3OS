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
