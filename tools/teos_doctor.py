#!/usr/bin/env python3
"""TEOS doctor: diagnóstico de SOLO LECTURA. No modifica el Bitaxe ni ningún archivo."""
import json, subprocess, time, urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IP = "192.168.18.45"
ICON = {"ok": "✅", "warn": "⚠️ ", "bad": "❌", "info": "ℹ️ "}
out = []

def add(level, title, detail=""):
    out.append((level, f"{ICON[level]} {title}" + (f"  ({detail})" if detail else "")))

def get(path):
    with urllib.request.urlopen(f"http://{IP}{path}", timeout=6) as r:
        return json.loads(r.read())

def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()

def running(pat):
    return subprocess.run(["pgrep", "-f", pat], capture_output=True).returncode == 0

def count(pat):
    r = subprocess.run(["pgrep", "-fc", pat], capture_output=True, text=True).stdout.strip()
    return int(r) if r.isdigit() else 0

def ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None

def age_min(rel):
    p = ROOT / rel
    return (time.time() - p.stat().st_mtime) / 60 if p.exists() else None

# 1. Bitaxe
try:
    d = get("/api/system/info")
except Exception as e:
    d = None
    add("bad", "El Bitaxe NO responde", str(e)[:70])
if d:
    up = (d.get("uptimeSeconds") or 0) / 3600
    add("ok" if up >= 24 else "warn", f"Encendido hace {up:.1f} h", f"último reinicio: {d.get('resetReason')}")
    t, vr = d.get("temp") or 0, d.get("vrTemp") or 0
    add("ok" if t < 58 and vr < 72 else "warn" if t < 65 and vr < 82 else "bad", f"Temperaturas ASIC {t:.0f} °C / VRM {vr:.0f} °C")
    hr, exp = d.get("hashRate_10m") or 0, d.get("expectedHashrate") or 0
    if exp:
        p = hr / exp * 100
        add("ok" if p >= 98 else "warn" if p >= 95 else "bad", f"Hashrate 10 min: {hr:.0f} GH/s = {p:.1f} % de lo esperado")
    a, r = d.get("sharesAccepted") or 0, d.get("sharesRejected") or 0
    if a + r:
        q = r / (a + r) * 100
        add("ok" if q < 1 else "warn" if q < 3 else "bad", f"Shares rechazadas {q:.2f} %", f"{r} de {a + r}")
    e = d.get("errorPercentage") or 0
    add("ok" if e < 1 else "warn" if e < 2.5 else "bad", f"Error de hashrate del ASIC {e:.2f} %")
    w = d.get("wifiRSSI") or -100
    add("ok" if w >= -65 else "warn" if w >= -75 else "bad", f"Señal WiFi {w} dBm", "lo ideal es -65 o mejor")
    try:
        o = get("/api/system/asic")
        o = o.get("asic", o)
        fr, vo = d.get("frequency"), d.get("coreVoltage")
        if fr in o.get("frequencyOptions", []) and vo in o.get("voltageOptions", []):
            add("ok", f"{fr} MHz / {vo} mV están en las listas de AxeOS")
        else:
            add("warn", f"{fr} MHz / {vo} mV no están en las listas de AxeOS", "bitaxe_control las rechaza; es inofensivo")
    except Exception:
        pass

# 2. Disponibilidad (últimas 24 h)
T = []
sp = ROOT / "data/raw/bitaxe_samples.marked.jsonl"
if sp.exists():
    cut = time.time() - 24 * 3600
    with sp.open(encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            t0 = ts(x.get("timestamp") or x.get("ts"))
            if t0 and t0 >= cut:
                T.append(t0)
    T.sort()
if len(T) > 10:
    gaps = [(T[i], T[i + 1] - T[i]) for i in range(len(T) - 1) if T[i + 1] - T[i] > 300]
    lost = sum(g for _, g in gaps) / 60
    if gaps:
        s0, g0 = max(gaps, key=lambda z: z[1])
        add("bad" if lost > 30 else "warn",
            f"{len(gaps)} corte(s) de datos en 24 h: {lost:.0f} min sin muestras ({100 - lost / 14.4:.1f} % de disponibilidad)",
            f"el mayor empezó a las {datetime.fromtimestamp(s0):%H:%M} y duró {g0 / 60:.0f} min; puede ser Bitaxe o recolector")
    else:
        add("ok", "Sin cortes de datos en las últimas 24 h")
ag = age_min("data/raw/bitaxe_samples.marked.jsonl")
if ag is None:
    add("bad", "No existe el archivo de muestras")
else:
    add("ok" if ag < 5 else "bad", f"Última muestra guardada hace {ag:.0f} min")

# 3. Servicios y procesos
wd = running("overclock_watchdog")
add("ok" if wd else "bad", "Watchdog de temperatura activo" if wd else "Watchdog de temperatura APAGADO", "" if wd else "no te protege del calor")
gd = running("core.guardian")
add("ok" if gd else "warn", "Guardian activo" if gd else "Guardian no está corriendo")
st = sh("systemctl is-active teos-ai-bridge.timer teos-neurona-rete.timer teos-neurona-mlp-lite.timer teos-evolve-predictor.timer").split()
add("ok" if st and all(s == "active" for s in st) else "warn", "Timers principales: " + ", ".join(st))
for name, pat in (("collector", "core.collector"), ("scheduler", "core.scheduler$"), ("web/server", "web/server.py")):
    n = count(pat)
    if n > 1:
        add("warn", f"{name}: {n} procesos duplicados")

# 4. Actividad
nf = sh("journalctl -u teos-neurona-rete.service --since '24 hours ago' --no-pager 2>/dev/null | grep -c 'Error conectando al Bitaxe'")
add("info", f"Fallos de conexión de rete_engine en 24 h: {nf}")
cnt = 0
pb = ROOT / "data/processed/ai_bridge_log.jsonl"
if pb.exists():
    with pb.open(encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            t0 = ts(x.get("timestamp"))
            if t0 and t0 >= time.time() - 86400:
                cnt += 1
add("info", f"AI Bridge: {cnt} cambio(s) de frecuencia en 24 h")
pp = ROOT / "data/processed/perfect_shares.jsonl"
if pp.exists():
    L = pp.read_text(encoding="utf-8", errors="ignore").splitlines()
    try:
        last = json.loads(L[-1]) if L else {}
    except Exception:
        last = {}
    add("info", f"Hitos de 0,00 % de error: {len(L)}", f"último: {str(last.get('timestamp'))[:16]}")
add("info", "Archivos sin commit en git: " + sh(f"cd {ROOT} && git status --short | wc -l"))

print(f"\n=== TEOS DOCTOR · {datetime.now():%Y-%m-%d %H:%M} ===\n")
for _, line in out:
    print(line)
nb = sum(1 for l, _ in out if l == "bad")
nw = sum(1 for l, _ in out if l == "warn")
print(f"\nResumen: {nb} fallo(s) ❌, {nw} aviso(s) ⚠️\n")
