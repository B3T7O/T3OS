#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3OS - ECG de Bitcoin (monitor en vivo del epoch de dificultad).

Lee mempool.space (sin API key, sin dependencias externas) y escribe
gym/state/ecg.json con las 3 metricas que pide el reporte:
  - progreso_pct         progreso del epoch actual (ciclo de 2016 bloques)
  - cambio_estimado_pct  cambio de dificultad estimado al retarget
  - bloques_restantes    bloques que faltan para el retarget
  - promedio_min/str     tiempo promedio por bloque en el epoch actual
Regla T3OS: si mempool.space no responde, ok=False y el bot muestra
"sin dato" - nunca inventa numeros.
"""
import datetime
import json
import os
import pathlib
import re
import time
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent.parent
STATE = BASE / "gym" / "state"
# URLs sobreescribibles por entorno (default: mempool.space publico)
ADJ_URL = os.environ.get("T3OS_MEMPOOL_ADJ", "https://mempool.space/api/v1/difficulty-adjustment")
TIP_URL = os.environ.get("T3OS_MEMPOOL_TIP", "https://mempool.space/api/blocks/tip/height")


def _fetch(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "T3OS-gym/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode()


def _parse_timeavg(s):
    """'9 min 48 sec' -> 9.8 (minutos). None si no se puede parsear."""
    total = 0.0
    m = re.search(r"(\d+)\s*hour", s)
    if m:
        total += int(m.group(1)) * 60
    m = re.search(r"(\d+)\s*min", s)
    if m:
        total += int(m.group(1))
    m = re.search(r"(\d+)\s*sec", s)
    if m:
        total += int(m.group(1)) / 60.0
    return round(total, 2) if total > 0 else None


def refresh_ecg():
    ts = int(time.time())
    ecg = {"ts": ts, "ts_h": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "ok": False, "fuente": "mempool.space"}
    # altura de punta (fallback: calcula el epoch desde el bloque actual)
    try:
        tip = int(_fetch(TIP_URL).strip())
        en_epoch = tip % 2016
        ecg.update({
            "bloque": tip,
            "epoch_num": tip // 2016,
            "progreso_pct": round(en_epoch / 2016 * 100.0, 1),
            "bloques_restantes": 2016 - en_epoch,
            "ok": True,
        })
    except Exception as e:
        print(f"[ecg] tip fallo: {e}", flush=True)
    # ajuste de dificultad (fuente principal de las 3 metricas)
    try:
        adj = json.loads(_fetch(ADJ_URL))
        if isinstance(adj, dict):
            if adj.get("progressPercent") is not None:
                ecg["progreso_pct"] = round(float(adj["progressPercent"]), 1)
            if adj.get("difficultyChange") is not None:
                ecg["cambio_estimado_pct"] = round(float(adj["difficultyChange"]), 2)
            if adj.get("remainingBlocks") is not None:
                ecg["bloques_restantes"] = int(adj["remainingBlocks"])
            if adj.get("nextRetargetHeight") is not None:
                ecg["retarget_altura"] = int(adj["nextRetargetHeight"])
            if adj.get("estimatedRetargetDate") is not None:
                ecg["retarget_est"] = datetime.datetime.fromtimestamp(
                    int(adj["estimatedRetargetDate"]), datetime.timezone.utc
                ).strftime("%Y-%m-%d %H:%M")
            ta = adj.get("timeAvg")
            if isinstance(ta, str) and ta:
                ecg["promedio_str"] = ta
                pm = _parse_timeavg(ta)
                if pm:
                    ecg["promedio_min"] = pm
            elif adj.get("expectedBlockTime"):
                ecg["promedio_min"] = round(float(adj["expectedBlockTime"]) / 60000.0, 2)
    except Exception as e:
        print(f"[ecg] difficulty-adjustment fallo: {e}", flush=True)
    # escritura atomica (el bot nunca lee un JSON a medias)
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = STATE / "ecg.json.tmp"
    tmp.write_text(json.dumps(ecg, ensure_ascii=False, indent=1))
    os.replace(tmp, STATE / "ecg.json")
    return ecg


if __name__ == "__main__":
    print(json.dumps(refresh_ecg(), ensure_ascii=False, indent=1))
