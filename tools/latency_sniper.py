#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "data" / "processed" / "axeos_logs.json"
OUTPUT_FILE = ROOT / "data" / "processed" / "latency_sniper.jsonl"
API = "https://mempool.space/api"

def fetch_json(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read())
    except:
        return None

def parse_ts(ts_str):
    """Convierte el string de tiempo del log a timestamp UNIX."""
    try:
        # El log tiene formato ISO: "2026-11-15T20:11:42.861277+00:00"
        # O el formato "2026-11-15T20:11:42.861277Z"
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        dt = datetime.fromisoformat(ts_str)
        return dt.timestamp()
    except:
        return None

def main():
    print("🎯 LATENCY SNIPER - Midiendo el tiempo de reacción...\n")

    # 1. Obtener los últimos 5 bloques de la red
    blocks = fetch_json(f"{API}/blocks")
    if not blocks:
        print("❌ No se pudo obtener la lista de bloques.")
        return

    recent_blocks = blocks[:5]
    print(f"📦 Analizando los últimos {len(recent_blocks)} bloques...\n")

    # 2. Leer los logs del Bitaxe
    if not LOG_FILE.exists():
        print("❌ No se encontró axeos_logs.json")
        return
    
    with LOG_FILE.open("r", encoding="utf-8", errors="ignore") as f:
        logs = json.load(f)
    
    # Filtrar solo los eventos stratum_v1_task
    tasks = [l for l in logs if l.get("category") == "stratum_v1_task"]
    if not tasks:
        print("❌ No hay tareas en los logs.")
        return

    results = []
    
    for block in recent_blocks:
        block_height = block.get("height")
        block_time = block.get("timestamp")
        block_hash = block.get("id")
        
        print(f"🔍 Bloque #{block_height} (Timestamp: {block_time})")

        # Buscar la tarea cuya hora de recepción sea inmediatamente posterior al bloque
        # (Nota: usamos un margen de 10 segundos para encontrar la tarea correcta)
        found = False
        for task in reversed(tasks):
            task_time = parse_ts(task.get("ts"))
            if task_time and block_time and task_time > block_time:
                # El delta en segundos
                delta = task_time - block_time
                
                # Filtrar deltas absurdos (el bloque tarda en propagarse)
                if 0 < delta < 15:
                    entry = {
                        "block_height": block_height,
                        "block_time": block_time,
                        "task_time": task.get("ts"),
                        "latency_seconds": round(delta, 4),
                        "latency_ms": round(delta * 1000, 2),
                        "task_message": task.get("message", "")[:100]
                    }
                    results.append(entry)
                    print(f"  ✅ Recibido en +{delta:.3f}s ({delta*1000:.0f} ms)")
                    found = True
                    break
        
        if not found:
            print(f"  ⚠️ No se encontró la tarea asociada en los logs.")

    if results:
        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with OUTPUT_FILE.open("a", encoding="utf-8") as f:
            for res in results:
                f.write(json.dumps(res) + "\n")
        print(f"\n✅ {len(results)} mediciones guardadas en {OUTPUT_FILE}")
        
        # Mostrar resumen
        avg_latency = sum(r["latency_ms"] for r in results) / len(results)
        min_latency = min(r["latency_ms"] for r in results)
        max_latency = max(r["latency_ms"] for r in results)
        print(f"\n📊 RESUMEN DE LATENCIA:")
        print(f"   Promedio:  {avg_latency:.2f} ms")
        print(f"   Mínima:    {min_latency:.2f} ms")
        print(f"   Máxima:    {max_latency:.2f} ms")
    else:
        print("\n⚠️ No se pudo asociar ninguna tarea con los bloques. Intenta de nuevo más tarde.")

if __name__ == "__main__":
    main()
