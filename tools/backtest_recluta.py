#!/usr/bin/env python3
"""
tools/backtest_recluta.py — Examen de sandbox para reclutas HF (regla 2 del plan).
Protocolo: train pasado -> predecir futuro -> comparar contra línea base.
El recluta SOLO LEE datos; escribe su veredicto en su propia carpeta.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECLUTA = ROOT / "models" / "recruits" / "chronos-bolt-tiny"
SALIDA = RECLUTA / "backtest_report.json"

def cargar_serie(path, campo, min_puntos=100):
    p = ROOT / path
    if not p.exists(): return None
    vals = []
    for l in p.read_text().splitlines():
        try:
            v = json.loads(l).get(campo)
            if isinstance(v, (int, float)): vals.append(float(v))
        except Exception: continue
    return vals if len(vals) >= min_puntos else None

def linea_base_naive(serie, horizonte):
    """Línea base: 'mañana seguirá como hoy' (persistencia). El rival a vencer."""
    return [serie[-1]] * horizonte

def mae(a, b):
    return sum(abs(x-y) for x, y in zip(a, b)) / len(a)

def examinar(serie, nombre, horizonte=24):
    corte = int(len(serie) * 0.8)
    train, test = serie[:corte], serie[corte:][:horizonte]
    if len(test) < horizonte // 2: return None

    import torch
    try:
        from chronos import ChronosBoltPipeline as Pipeline   # modelos Bolt (nuestro caso)
    except ImportError:
        from chronos import ChronosPipeline as Pipeline       # fallback: Chronos clásico
    pipe = Pipeline.from_pretrained(str(RECLUTA), torch_dtype=torch.float32)
    out = pipe.predict(torch.tensor(train), prediction_length=horizonte)
    # Bolt devuelve (quantiles, mean); clásico devuelve solo quantiles
    forecast = (out[1][0].tolist() if isinstance(out, tuple)
                else out[0].mean(dim=0).tolist())

    mae_recluta = mae(forecast[:len(test)], test)
    mae_base = mae(linea_base_naive(train, len(test)), test)
    return {"serie": nombre, "puntos_train": len(train), "puntos_test": len(test),
            "mae_recluta": round(mae_recluta, 4), "mae_linea_base": round(mae_base, 4),
            "veredicto": "MEJOR" if mae_recluta < mae_base else "PEOR"}

def main():
    print("=== EXAMEN DE SANDBOX — recluta chronos-bolt-tiny ===")
    resultados = []
    exámenes = [
        ("gym/state/twin_feed.jsonl", "temp", "temperatura ASIC"),
        ("gym/state/twin_feed.jsonl", "power", "potencia W"),
        ("data/processed/pulse_series.jsonl", "interval_min", "latido Bitcoin (min)"),
    ]
    for path, campo, nombre in exámenes:
        serie = cargar_serie(path, campo)
        if not serie:
            print(f"  ⚠️ {nombre}: datos insuficientes — omitido"); continue
        print(f"  🔬 Examinando {nombre} ({len(serie)} puntos)...")
        try:
            r = examinar(serie, nombre)
            if r:
                emoji = "✅" if r["veredicto"] == "MEJOR" else "❌"
                print(f"    {emoji} MAE recluta={r['mae_recluta']} vs base={r['mae_linea_base']} → {r['veredicto']}")
                resultados.append(r)
        except Exception as e:
            print(f"    ⚠️ error: {e.__class__.__name__}: {e}")

    veredicto_final = ("PROMOCIONAR" if any(r["veredicto"]=="MEJOR" for r in resultados)
                       else "DESCARTAR" if resultados else "SIN_DATOS")
    reporte = {"recluta": "chronos-bolt-tiny", "fecha": str(datetime.now()),
               "regla": "promover solo si supera línea base (persistencia)",
               "resultados": resultados, "veredicto_final": veredicto_final}
    SALIDA.write_text(json.dumps(reporte, indent=2, ensure_ascii=False))
    print(f"\n🏆 VEREDICTO FINAL: {veredicto_final} → {SALIDA}")

if __name__ == "__main__":
    from datetime import datetime
    main()
