#!/usr/bin/env python3
"""
T3OS KPI Report — ¿es el sistema mejor esta semana que la pasada?
Compara medias (últimos 7 días vs 7 anteriores) de cada campo numérico disponible.
Defensivo: se adapta al esquema real de cada archivo.
"""
import json, statistics
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "processed"

SOURCES = [
    ("bitaxe_health_log.jsonl", ["temp", "error_pct", "j_per_th", "instability_prob"], "🩺 Salud y eficiencia (J/TH real)"),
    ("perfect_shares.jsonl",   ["temp", "freq", "shares", "interval"],          "🏆 Hitos (perfect shares)"),
    ("ai_bridge_log.jsonl",    ["new_freq"],                                     "🧠 Decisiones del Bridge"),
    ("shadow_evaluation.jsonl",["err", "error", "prob_v4", "prob_moe"],          "👻 Evaluador sombra"),
    ("latency_sniper_rt.jsonl",["latency", "latency_ms", "delta_s"],             "⏱️ Latencia"),
]

def parse_ts(v):
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v if v < 1e12 else v / 1000, tz=timezone.utc)
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except Exception:
        return None

def load_jsonl(path, cap=200000):
    rows = []
    if not path.exists():
        return rows
    with path.open(errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows[-cap:]

def weekly(rows, field):
    now = datetime.now(timezone.utc)
    a, b = [], []
    for r in rows:
        ts = parse_ts(r.get("timestamp") or r.get("ts") or r.get("time") or r.get("created_at"))
        v = r.get(field)
        if ts is None or isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        age = (now - ts).total_seconds() / 86400
        if 0 <= age < 7:
            a.append(v)
        elif 7 <= age < 14:
            b.append(v)
    return a, b

def is_lower_better(field):
    fl = field.lower()
    return any(x in fl for x in ("temp", "err", "latency", "interval", "ape"))

def compare(rows, field):
    a, b = weekly(rows, field)
    if len(a) < 5 or len(b) < 5:
        return f"     {field}: datos insuficientes (esta sem {len(a)} / anterior {len(b)})"
    ma, mb = statistics.mean(a), statistics.mean(b)
    delta = (ma - mb) / mb * 100 if mb else 0.0
    if abs(delta) < 0.5:
        v = "➡️ estable"
    elif (delta < 0) == is_lower_better(field):
        v = "✅ mejora"
    else:
        v = "⚠️ empeora"
    return f"     {field}: {mb:.3f} → {ma:.3f} ({delta:+.1f}%) {v}"

def main():
    print("📊 T3OS KPI REPORT — esta semana vs semana pasada\n")
    now = datetime.now(timezone.utc)
    for fname, fields, title in SOURCES:
        rows = load_jsonl(D / fname)
        print(f"── {title} ({fname}: {len(rows)} líneas)")
        if not rows:
            print("     (sin datos)\n")
            continue
        avail = [k for k, v in rows[-1].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
        use = [f for f in fields if f in avail] or avail[:4]
        for f in use:
            print(compare(rows, f))
        if fname == "ai_bridge_log.jsonl":
            ca = cb = 0
            for r in rows:
                ts = parse_ts(r.get("timestamp"))
                if not ts:
                    continue
                age = (now - ts).total_seconds() / 86400
                if 0 <= age < 7:
                    ca += 1
                elif 7 <= age < 14:
                    cb += 1
            print(f"     decisiones/semana: {cb} → {ca}")
        print()

if __name__ == "__main__":
    main()
