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
        return False  # proceso vivo pero colgado (sin latido 10 min)
    return True


def linea_gym_extra():
    """Linea para el informe: estado REAL del Bucle + contador de ceros.
    Va bien al final del informe (el parche la inserta por ti)."""
    st = _read_status()
    iv = st.get("intervalo_s", 60)
    try:
        iv = int(iv)
    except Exception:
        iv = 60
    if _loop_vivo(st):
        base = "✅ Bucle: ACTIVO (pid %s, ciclo %s, cada %ds)" % (
            st.get("pid", "?"), st.get("ciclos", "?"), iv)
    else:
        base = "❌ Bucle: INACTIVO — arranca con: bash gym/run_gym_loop.sh"
    z = st.get("zero") or {}
    return ("\n%s | ✅ Ceros 0%% → HW: %s · Gemelo: %s | Racha: %s (mejor %s)"
            % (base, z.get("hw", 0), z.get("twin", 0),
               z.get("racha", 0), z.get("mejor_racha", 0)))


def seccion_ecg():
    """Seccion [8] BITCOIN ECG - Monitor en Vivo del Epoch (2016 bloques):
    PROMEDIO EPOCH / CAMBIO ESTIMADO / BLOQUES RESTANTES."""
    p = None
    if _ecg:
        try:
            p = _ecg.pulse()
        except Exception:
            p = None
    if not p:
        return ("\n📈 [8] BITCOIN ECG — MONITOR EN VIVO\n"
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
        "\n📈 [8] BITCOIN ECG — MONITOR EN VIVO",
        "⛏️ Epoch #%s · Bloque #%s · progreso: %s%%" % (ep, blq, _fmt(p.get("progreso_pct"))),
        "⏱️ PROMEDIO EPOCH: %s min/bloque" % _fmt(p.get("promedio_epoch_min")),
        "📊 CAMBIO ESTIMADO: %s (dificultad al retarget)" % _sgn(p.get("cambio_estimado_pct")),
        "🧱 BLOQUES RESTANTES: %s (~%s)" % (p.get("bloques_restantes", "-"),
                                            _ecg.eta_str(p) if _ecg else "-"),
        "🧠 Gemelo ← ECG feats: %s · fuente: %s" % (fb, p.get("fuente", "-")),
    ])


if __name__ == "__main__":
    print(linea_gym_extra())
    print(seccion_ecg())
