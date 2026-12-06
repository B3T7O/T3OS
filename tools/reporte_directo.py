#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3OS - reporte unificado de 12 puntos para Telegram @T3OS.

SOLO LEE datos reales: API del Bitaxe en vivo + gym/state/ (escrito por
gym_loop.py, el escritor). Regla de la casa: si un dato no existe, se
muestra el MOTIVO - nunca un 0.0 ni un N/A falso que finja salud.

Token por variable de entorno o ~/.t3os_env (fuera del repo, chmod 600):
  T3OS_BOT_TOKEN=...      (el NUEVO token tras revocar el viejo en @BotFather)
  T3OS_CHAT_ID=...
"""
import datetime
import json
import os
import pathlib
import time
import urllib.parse
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent.parent
STATE = BASE / "gym" / "state"
PERFECT = BASE / "data" / "processed" / "perfect_shares.jsonl"
CHAMP = BASE / "data" / "processed" / "evolve_champion.json"
BRIDGE = BASE / "data" / "processed" / "ai_bridge_log.jsonl"
CRYPTO = BASE / "data" / "audit" / "crypto_audit.json"
BITAXE_URL = os.environ.get("T3OS_BITAXE_URL", "http://192.168.18.45/api/system/info")


def load_env():
    env = dict(os.environ)
    p = pathlib.Path.home() / ".t3os_env"
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, val = line.partition("=")
                val = val.strip().strip('"').strip("'")
                if val and not env.get(k.strip()):
                    env[k.strip()] = val
    return env


ENV = load_env()
TOKEN = ENV.get("T3OS_BOT_TOKEN", "")
CHAT_ID = ENV.get("T3OS_CHAT_ID", "")


def read_json(p):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except Exception:
        return {}


def last_jsonl(p):
    try:
        with open(p) as f:
            lines = f.readlines()
        return json.loads(lines[-1]) if lines else {}
    except Exception:
        return {}


def count_lines(p):
    try:
        with open(p) as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def edad(seg):
    if seg is None:
        return "s/d"
    s = max(int(seg), 0)
    if s < 90:
        return f"hace {s}s"
    if s < 5400:
        return f"hace {s // 60}m"
    if s < 172800:
        return f"hace {s // 3600}h"
    return f"hace {s // 86400}d"


def file_age(p):
    try:
        return time.time() - pathlib.Path(p).stat().st_mtime
    except OSError:
        return None


def nps(x, dec=1, suf=""):
    """Numero con sufijo o 's/d' (sin dato). Nunca finge un cero."""
    if isinstance(x, (int, float)):
        return f"{float(x):.{dec}f}{suf}"
    return "s/d"


def signed(x, dec=2):
    if isinstance(x, (int, float)):
        return f"{float(x):+.{dec}f}%"
    return "s/d"


def poll_hw(timeout=5):
    try:
        req = urllib.request.Request(BITAXE_URL, headers={"User-Agent": "T3OS-bot/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def git_head():
    try:
        head = (BASE / ".git" / "HEAD").read_text().strip()
        if head.startswith("ref: "):
            ref = head[5:]
            branch = ref.rsplit("/", 1)[-1]
            sha = (BASE / ".git" / ref).read_text().strip()[:7]
            return f"{branch}@{sha}"
        return head[:7]
    except Exception:
        return "s/d"


def _ts(v):
    """ts real -> epoch float. Acepta numero (bucle nuevo) o texto ISO como
    '2026-12-05T08:35:27+00:00' (el merge viejo). Si no se puede
    interpretar devuelve None - nunca inventa un tiempo."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except ValueError:
            try:
                dt = datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.astimezone()
                return dt.timestamp()
            except Exception:
                return None
    return None


def _d(v):
    return v if isinstance(v, dict) else {}


def generar(hw):
    now = time.time()
    status = read_json(STATE / "status.json")
    st_ts = _ts(status.get("ts"))
    st_age = (now - st_ts) if st_ts else None
    fresh = st_ts is not None and st_age < 180
    # los archivos del bucle son la fuente primaria (regla de la casa);
    # el copia embebida en status.json queda como respaldo por si el
    # merge viejo la pisa con su esquema antiguo
    ecg = _d(read_json(STATE / "ecg.json")) or _d(status.get("ecg"))
    ceros = _d(read_json(STATE / "zero_error.json")) or _d(status.get("ceros"))
    lat = _d(read_json(STATE / "latency.json")) or _d(status.get("latencia"))

    if fresh and isinstance(hw, dict):
        estado = "🟢 EN VIVO"
    elif fresh:
        estado = "🟡 PARCIAL (API Bitaxe sin respuesta)"
    else:
        estado = "🔴 ESCRITOR CAIDO (el cron lo revive en <=5 min)"

    secs = []

    # [1] HARDWARE
    hwv = hw if isinstance(hw, dict) else (status.get("hw_ultimo") or {})
    if hwv:
        fuente_hw = "API en vivo" if isinstance(hw, dict) else \
            f"snapshot del bucle ({edad(file_age(STATE / 'status.json'))})"
        secs.append(
            "▶ 1 HARDWARE\n"
            f"   Freq {nps(hwv.get('frequency'), 0, ' MHz')} | Temp {nps(hwv.get('temp'))} C"
            f" | Err {nps(hwv.get('errorPercentage'), 2, '%')}\n"
            f"   Hashrate {nps(hwv.get('hashrate'), 0, ' GH/s')} | Power {nps(hwv.get('power'), 1, ' W')}\n"
            f"   Fuente: {fuente_hw}"
        )
    else:
        secs.append("▶ 1 HARDWARE\n   sin dato: API Bitaxe caida y el bucle no tiene snapshot")

    # [2] PRECISION PERFECTA
    hitos = count_lines(PERFECT)
    if hitos:
        lastp = last_jsonl(PERFECT)
        secs.append(
            "▶ 2 PRECISION PERFECTA\n"
            f"   🏆 Hitos registrados: {hitos}\n"
            f"   Ultimo: {str(lastp.get('timestamp', 's/d'))[:19]} | archivo {edad(file_age(PERFECT))}"
        )
    else:
        secs.append("▶ 2 PRECISION PERFECTA\n   sin archivo perfect_shares.jsonl - sin hitos todavia")

    # [3] CONTADOR DE CEROS
    tot = ceros.get("ceros_totales") if isinstance(ceros, dict) else None
    if tot is None:
        secs.append(
            "▶ 3 CONTADOR DE CEROS\n"
            "   aun sin registro: el bucle cuenta 1 por cada ciclo (60s) con error exacto 0.00%"
        )
    else:
        # el historial completo vive en zero_error.json (status.json lleva el resumen)
        hist = read_json(STATE / "zero_error.json").get("historial") or []
        ult = hist[-1] if hist else {}
        secs.append(
            "▶ 3 CONTADOR DE CEROS\n"
            f"   ✅ Ceros totales: {tot} (veces que el sistema dio 0.00% de error)\n"
            f"   🔥 Racha actual: {nps(ceros.get('racha_actual'), 0)} ciclos"
            f" | 🏅 Mejor racha: {nps(ceros.get('mejor_racha'), 0)}\n"
            f"   ⏱️ Ultimo cero: {ceros.get('ultimo_cero', 's/d')}"
            f" (hr {nps(ult.get('hr'), 0, ' GH/s')}, temp {nps(ult.get('temp'))} C)"
        )

    # [4] IA
    champ = read_json(CHAMP)
    if champ:
        ape = champ.get("ape_mean")
        mlp = (champ.get("weights") or {}).get("mlp_lite")
        mlp_s = nps(mlp * 100, 1, "%") if isinstance(mlp, (int, float)) else "s/d"
        secs.append(
            "▶ 4 IA (CAMPEON EVOLUTIVO)\n"
            f"   🧬 APE: {nps(ape, 2, '%')} | Peso MLP Lite: {mlp_s}"
        )
    else:
        secs.append("▶ 4 IA (CAMPEON EVOLUTIVO)\n   sin dato - evolve_champion.json no existe todavia")

    # [5] AUDITORIA CRIPTOGRAFICA
    crypto = read_json(CRYPTO)
    if crypto:
        merkle = str(crypto.get("merkle_root") or "")[:16]
        txs = crypto.get("segwit_validated", crypto.get("txs"))
        secs.append(
            "▶ 5 AUDITORÍA CRIPTOGRÁFICA\n"
            f"   🧱 Bloque auditado: #{nps(crypto.get('block_height'), 0)}"
            f" | Tx validadas: {nps(txs, 0)}\n"
            f"   🔗 Merkle: {merkle}..."
        )
    else:
        secs.append("▶ 5 AUDITORÍA CRIPTOGRÁFICA\n   sin dato - crypto_audit.json no existe")

    # [6] GIMNASIO Y GEMELO
    if st_ts is None:
        secs.append(
            "▶ 6 GIMNASIO Y GEMELO\n"
            "   sin dato - el escritor (gym_loop) no corre.\n"
            "   El cron lo revive en <=5 min, o lanza: nohup gym/run_gym_loop.sh > /dev/null 2>&1 &"
        )
    else:
        warn = "" if fresh else f"\n   ⚠️ status congelado {edad(st_age)} - escritor caido, el cron lo reviva"
        secs.append(
            "▶ 6 GIMNASIO Y GEMELO\n"
            f"   🟢 Bucle {status.get('bucle', 's/d')} (pid {nps(status.get('pid'), 0)})"
            f" | ciclo {nps(status.get('ciclos'), 0)}"
            f" | uptime {nps(status.get('uptime_min'))} min\n"
            f"   📊 Muestras dataset: {nps(status.get('muestras'), 0)}"
            f" | status {edad(st_age)}{warn}"
        )

    # [7] AI BRIDGE
    bridge = last_jsonl(BRIDGE)
    err_real = last_jsonl(PERFECT).get("error_rate")
    pw = hwv.get("power") if hwv else None
    hr = hwv.get("hashrate") if hwv else None
    eff = None
    try:
        if isinstance(pw, (int, float)) and isinstance(hr, (int, float)) and hr > 0:
            eff = float(pw) / (float(hr) / 1000.0)
    except (TypeError, ValueError):
        eff = None
    eff_s = f"{eff:.1f} J/TH (power real)" if eff else "s/d (sin campo power en el API)"
    secs.append(
        "▶ 7 AI BRIDGE\n"
        f"   📝 Decisión: {bridge.get('reason', 's/d')}\n"
        f"   🎭 Error real: {nps(err_real, 3, '%')} | Eficiencia: {eff_s}"
    )

    # [8] RED Y CRIPTO
    blq = ecg.get("bloque")
    fee = crypto.get("fee_sat_vb", crypto.get("fee"))
    mem_txs = crypto.get("mempool_txs", crypto.get("mempool_size"))
    extras = []
    if mem_txs is not None:
        extras.append(f"Mempool: {mem_txs} txs")
    if fee is not None:
        extras.append(f"Fee: {fee} sat/vB")
    ex_s = " | ".join(extras) if extras else "sin extras en crypto_audit.json"
    b8 = f"#{blq}" if blq is not None else "s/d"
    ecg_ts = _ts(ecg.get("ts"))
    e8 = edad(now - ecg_ts) if ecg_ts else "s/d"
    secs.append(
        "▶ 8 RED Y CRIPTO\n"
        f"   🧱 Bloque actual: {b8} (vía ECG, {e8})\n"
        f"   {ex_s}"
    )

    # [9] BITCOIN ECG
    if ecg.get("ok"):
        prom = ecg.get("promedio_str") or \
            (f"{ecg.get('promedio_min')} min/bloque" if ecg.get("promedio_min") else "s/d")
        eage = edad(now - ecg_ts) if ecg_ts else "s/d"
        warn9 = " ⚠️ congelado - el bucle reintenta" if (ecg_ts and now - ecg_ts > 700) else ""
        secs.append(
            "▶ 9 BITCOIN ECG (MONITOR EN VIVO)\n"
            f"   Epoch #{nps(ecg.get('epoch_num'), 0)}"
            f" | Progreso: {nps(ecg.get('progreso_pct'), 1, '%')}{warn9}\n"
            f"   📦 BLOQUES RESTANTES: {nps(ecg.get('bloques_restantes'), 0)}"
            f" | 📉 CAMBIO ESTIMADO: {signed(ecg.get('cambio_estimado_pct'))}\n"
            f"   ⏱️ PROMEDIO EPOCH: {prom}"
            f" | 🔁 Retarget est: {ecg.get('retarget_est', 's/d')} UTC\n"
            f"   Dato {eage} (refresco ~5 min) | feature del gemelo"
        )
    else:
        secs.append(
            "▶ 9 BITCOIN ECG (MONITOR EN VIVO)\n"
            "   sin dato - mempool.space no respondio; el bucle reintenta cada ciclo"
        )

    # [10] CUANTICO
    qs = status.get("quantum_risk_score")
    qd = status.get("quantum_days_to_break")
    if qs is not None or qd is not None:
        secs.append(
            "▶ 10 CUÁNTICO (EXP-088)\n"
            f"   🛡️ Riesgo ECDSA: {nps(qs, 3)} | ⏳ Días al quiebre: {nps(qd, 0)}"
        )
    else:
        secs.append(
            "▶ 10 CUÁNTICO (EXP-088)\n"
            "   sin dato - modulo EXP-088 no instalado (data/audit/quantum_exp088.json)"
        )

    # [11] LATENCY SNIPER
    def rat(ms, good, mid):
        if not isinstance(ms, (int, float)):
            return ""
        return "🟢" if ms <= good else ("🟡" if ms <= mid else "🔴")

    bx = lat.get("bitaxe_ms") if isinstance(lat, dict) else None
    mp = lat.get("mempool_ms") if isinstance(lat, dict) else None
    if bx is None and mp is None:
        secs.append("▶ 11 LATENCY SNIPER\n   sin dato - el bucle mide el RTT en cada ciclo")
    else:
        secs.append(
            "▶ 11 LATENCY SNIPER\n"
            f"   ⚡ Bitaxe API: {nps(bx)} ms {rat(bx, 50, 200)}"
            f" | 🌍 mempool.space: {nps(mp)} ms {rat(mp, 300, 800)}\n"
            "   🎯 criterio: LAN <50ms 🟢 | WAN <300ms 🟢"
        )

    # [12] SALUD T3OS
    lg_age = file_age(BASE / "gym" / "logs" / "loop_guard.log")
    if lg_age is not None and lg_age < 660:
        cron_s = f"🟢 ACTIVO (ultima ronda {edad(lg_age)})"
    else:
        cron_s = "🔴 sin rondas recientes - revisa: crontab -l | sudo service cron start"
    feed_rows = count_lines(STATE / "twin_feed.jsonl")
    bucle_s = f"ACTIVE, status {edad(st_age)}" if st_ts else "CAIDO"
    secs.append(
        "▶ 12 SALUD T3OS\n"
        f"   ⏱️ Bucle: {bucle_s} | 🛡️ Cron guardia: {cron_s}\n"
        f"   🧠 twin_feed.jsonl: {feed_rows} filas de aprendizaje (err + ECG)\n"
        f"   🔖 git: {git_head()}"
    )
    return secs, estado


def enviar(texto):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": texto[:4096]}).encode()
    req = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            r.read()
        print("✅ enviado a Telegram")
    except Exception as e:
        print(f"❌ fallo envio: {e}")


def main():
    print("Generando reporte (solo lectura, no toca el hardware)...")
    hw = poll_hw()
    secs, estado = generar(hw)
    now_s = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header = f"🦾 T3OS - REPORTE UNIFICADO (12 puntos)\n{estado} | {now_s}"
    LIM = 3800  # margen bajo el limite de 4096 de Telegram
    msgs, cur = [], ""
    for s in secs:
        cand = (cur + "\n\n" + s) if cur else s
        if len(cand) > LIM and cur:
            msgs.append(cur)
            cur = s
        else:
            cur = cand
    if cur:
        msgs.append(cur)
    n = len(msgs)
    for i, m in enumerate(msgs):
        h = header if n == 1 else f"{header}  [{i + 1}/{n}]"
        out = h + "\n\n" + m + f"\n\n✅ Solo datos reales - nada inventado | {now_s}"
        print(out)
        print("-" * 52)
        if TOKEN and CHAT_ID:
            enviar(out)
        else:
            print("(sin token/chat_id en ~/.t3os_env: NO envio a Telegram, solo muestro aqui)")


if __name__ == "__main__":
    main()
