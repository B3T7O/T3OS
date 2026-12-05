#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3OS - bucle del gimnasio: EL ESCRITOR UNICO de gym/state/.

Cada ciclo (60s):
  1. Sonderea el API del Bitaxe (freq/temp/error/hashrate/power) + mide RTT.
  2. Contador de ceros: si errorPercentage == 0.00 -> +1 en zero_error.json
     (ceros_totales, racha_actual, mejor_racha, historial de los ultimos 20).
  3. Cada 5 ciclos (~5 min) refresca el ECG de Bitcoin via ecg_bitcoin.py.
  4. Agrega una fila a twin_feed.jsonl (features reales para el gemelo:
     err + ECG juntos, para que aprenda con la señal de ceros y el retarget).
  5. Cada 30 ciclos intenta train_nash.py (best-effort, si falla no pasa nada).
  6. Escribe status.json (bucle/pid/ciclos/muestras/ecg/ceros/latencia/quantum).

Regla T3OS: nunca inventa datos - lo que falta va null y el bot muestra el motivo.
"""
import datetime
import json
import os
import pathlib
import sys
import time
import traceback
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "gym"))
from ecg_bitcoin import refresh_ecg  # noqa: E402

STATE = BASE / "gym" / "state"
LOGS = BASE / "gym" / "logs"
PERFECT = BASE / "data" / "processed" / "perfect_shares.jsonl"
QUANTUM = BASE / "data" / "audit" / "quantum_exp088.json"
BITAXE_URL = os.environ.get("T3OS_BITAXE_URL", "http://192.168.18.45/api/system/info")
PERIOD = int(os.environ.get("T3OS_PERIOD", "60"))
ECG_EVERY = 5      # refresco de ECG cada N ciclos
TRAIN_EVERY = 30   # intento de entrenamiento cada N ciclos
FEED_MAX = 5 * 1024 * 1024  # rota twin_feed.jsonl al llegar a 5 MB


def now_h():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fetch_json(url, timeout=6):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "T3OS-gym/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        print(f"[hw] {url} fallo: {e}", flush=True)
        return None


def read_json(p):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except Exception:
        return {}


def atomic(p, obj):
    tmp = pathlib.Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    os.replace(tmp, p)


def count_lines(p):
    try:
        with open(p) as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def git_head():
    try:
        head = (BASE / ".git" / "HEAD").read_text().strip()
        if head.startswith("ref: "):
            ref = head[5:]
            return (BASE / ".git" / ref).read_text().strip()[:7]
        return head[:7]
    except Exception:
        return None


def main():
    STATE.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    pid = os.getpid()
    prev = read_json(STATE / "status.json")
    ciclos = int(prev.get("ciclos") or 0)
    inicio_ts = int(prev.get("inicio_ts") or time.time())
    ecg = read_json(STATE / "ecg.json")
    print(f"[{now_h()}] gym_loop pid={pid} arranca (ciclos base {ciclos}, "
          f"periodo {PERIOD}s, bitaxe {BITAXE_URL})", flush=True)
    while True:
        try:
            ciclos += 1
            t0 = time.time()
            # -- 1) hardware (una sola llamada, con RTT medido)
            ta = time.perf_counter()
            hw = fetch_json(BITAXE_URL, timeout=6)
            bitaxe_ms = round((time.perf_counter() - ta) * 1000.0, 1) if isinstance(hw, dict) else None
            err = None
            if isinstance(hw, dict):
                try:
                    err = float(hw.get("errorPercentage"))
                except (TypeError, ValueError):
                    err = None
            # -- 2) contador de ceros (1 conteo por ciclo con error exacto 0.00)
            ceros = read_json(STATE / "zero_error.json")
            tot = int(ceros.get("ceros_totales") or 0)
            racha = int(ceros.get("racha_actual") or 0)
            mejor = int(ceros.get("mejor_racha") or 0)
            if err == 0.0:
                tot += 1
                racha += 1
                mejor = max(mejor, racha)
                hist = ceros.get("historial") or []
                hist.append({"ts_h": now_h(), "hr": hw.get("hashrate"),
                             "temp": hw.get("temp"), "freq": hw.get("frequency")})
                ceros = {"ts": int(t0), "ts_h": now_h(), "ceros_totales": tot,
                         "racha_actual": racha, "mejor_racha": mejor,
                         "ultimo_cero": now_h(), "historial": hist[-20:]}
                atomic(STATE / "zero_error.json", ceros)
                print(f"[{now_h()}] CERO #{tot} (racha {racha}, mejor {mejor})", flush=True)
            else:
                if racha != 0:
                    ceros["racha_actual"] = 0
                    ceros["ts"] = int(t0)
                    ceros["ts_h"] = now_h()
                    atomic(STATE / "zero_error.json", ceros)
                racha = 0
            # -- 3) ECG de Bitcoin cada ECG_EVERY ciclos, o si nunca hubo dato bueno
            mempool_ms = None
            if (ciclos % ECG_EVERY == 1) or not ecg.get("ok"):
                tm = time.perf_counter()
                try:
                    ecg = refresh_ecg()
                except Exception as e:
                    print(f"[{now_h()}] ecg fallo: {e}", flush=True)
                mempool_ms = round((time.perf_counter() - tm) * 1000.0, 1)
            # -- 4) twin_feed: features reales para el gemelo (solo con hw real)
            feed = STATE / "twin_feed.jsonl"
            if isinstance(hw, dict):
                row = {"ts": int(t0), "ts_h": now_h(),
                       "freq": hw.get("frequency"), "temp": hw.get("temp"),
                       "err": err, "hr": hw.get("hashrate"), "power": hw.get("power"),
                       "vr_temp": hw.get("vrTemp"),
                       "epoch_prog": ecg.get("progreso_pct"),
                       "cambio_est": ecg.get("cambio_estimado_pct"),
                       "restantes": ecg.get("bloques_restantes"),
                       "racha_ceros": racha}
                with open(feed, "a") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if feed.exists() and feed.stat().st_size > FEED_MAX:
                os.replace(feed, STATE / "twin_feed.1.jsonl")
            # -- 5) entrenamiento best-effort (si falla, el bucle sigue)
            if ciclos % TRAIN_EVERY == 0:
                print(f"[{now_h()}] intento train_nash (best-effort)", flush=True)
                os.system(f"cd '{BASE}' && timeout 180 python3 gym/train_nash.py "
                          f">> gym/logs/train.log 2>&1")
            # -- 6) quantum: passthrough honesto (si el modulo no existe -> null)
            q = read_json(QUANTUM)
            q_score = q.get("riesgo_ecdsa", q.get("risk_score"))
            q_days = q.get("dias_quiebre", q.get("days_to_break"))
            # -- status.json: la unica fuente de verdad del bot
            status = {
                "ts": int(t0), "ts_h": now_h(),
                "bucle": "ACTIVE", "pid": pid, "ciclos": ciclos,
                "inicio_ts": inicio_ts,
                "uptime_min": round((t0 - inicio_ts) / 60.0, 1),
                "muestras": count_lines(PERFECT),
                "hw_ultimo": hw if isinstance(hw, dict) else None,
                "ecg": ecg,
                "ceros": {"ceros_totales": tot, "racha_actual": racha,
                          "mejor_racha": mejor, "ultimo_cero": ceros.get("ultimo_cero")},
                "latencia": {"bitaxe_ms": bitaxe_ms, "mempool_ms": mempool_ms},
                "quantum_risk_score": q_score, "quantum_days_to_break": q_days,
                "git_head": git_head(),
            }
            atomic(STATE / "status.json", status)
            atomic(STATE / "latency.json", {"ts": int(t0), "ts_h": now_h(),
                                            "bitaxe_ms": bitaxe_ms,
                                            "mempool_ms": mempool_ms})
            print(f"[{now_h()}] ciclo {ciclos}: hw={'ok' if isinstance(hw, dict) else 'SIN DATO'} "
                  f"err={err} ceros={tot} ecg={'ok' if ecg.get('ok') else 'pendiente'} "
                  f"({round(time.time() - t0, 1)}s)", flush=True)
        except Exception:
            traceback.print_exc()
        time.sleep(PERIOD)


if __name__ == "__main__":
    main()
