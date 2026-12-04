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

    # 1) vivo?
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

    # 2) estado real
    st = _read(STATUS_PATH) or {}
    print("[2] status.json: bucle=%s muestras=%s precision=%s ceros(HW/T)=%s/%s" % (
        st.get("bucle"), st.get("muestras"), st.get("precision"),
        (st.get("zero") or {}).get("hw"), (st.get("zero") or {}).get("twin")))
    ecg = st.get("ecg") or {}
    if ecg:
        print("    ecg: bloque #%s | cambio %s%% | restantes %s (fuente: %s)" % (
            ecg.get("bloque"), ecg.get("cambio_estimado_pct"),
            ecg.get("bloques_restantes"), ecg.get("fuente")))

    # 3) JSON del bot que se fusionan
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

    # 4) lineas del bot que deciden INACTIVO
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
