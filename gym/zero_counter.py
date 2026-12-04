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

    # -- persistencia -------------------------------------------------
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

    # -- API ----------------------------------------------------------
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
