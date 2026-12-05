#!/usr/bin/env python3
"""
Latency Sniper con WebSocket.
Mide el tiempo entre que mempool.space avisa del bloque (via WS) y que
nuestro Bitaxe recibe el mining.notify correspondiente (via axeos_logs.json).

Ambos timestamps son locales (mismo reloj, sin skew).
Salida append-only: data/processed/latency_sniper_ws.jsonl
"""
import json
import time
import threading
import websocket
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "data" / "processed" / "proxy_notifies.jsonl"
OUTPUT_FILE = ROOT / "data" / "processed" / "latency_sniper_ws.jsonl"
WS_URL = "wss://mempool.space/api/v1/ws"

# Buffer circular de bloques vistos: height -> (t_local, block_hash)
_blocks = {}
_lock = threading.Lock()
_last_logged_height = None


def parse_ts(ts_str):
    try:
        if ts_str and ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        return datetime.fromisoformat(ts_str).timestamp()
    except Exception:
        return None


def find_notify_for_block(block_time_local, block_height):
    """Lee proxy_notifies.jsonl y busca el primer notify posterior al aviso del bloque."""
    if not LOG_FILE.exists():
        return None, None
    try:
        with LOG_FILE.open("r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception:
        return None, None
    
    for line in reversed(lines[-100:]):  # Solo las ultimas 100 lineas
        try:
            entry = json.loads(line.strip())
        except Exception:
            continue
        t_local = entry.get("t_local")
        if t_local is None:
            continue
        delta = t_local - block_time_local
        if -10.0 <= delta <= 30.0:
            return t_local, None
    return None, None


def record(block_height, block_hash, t_block_local):
    global _last_logged_height
    if _last_logged_height is not None and block_height <= _last_logged_height:
        return  # duplicado o desordenado
    _last_logged_height = block_height

    # Esperar hasta 15 s a que aparezca el notify
    t_notify_local = None
    notify_iso = None
    for _ in range(15):
        t_notify_local, notify_iso = find_notify_for_block(t_block_local, block_height)
        if t_notify_local is not None:
            break
        time.sleep(1)

    latency_ms = None
    if t_notify_local is not None:
        latency_ms = round((t_notify_local - t_block_local) * 1000, 2)

    row = {
        "block_height": block_height,
        "block_hash": block_hash[:16] if block_hash else None,
        "t_block_local": round(t_block_local, 3),
        "t_notify_local": round(t_notify_local, 3) if t_notify_local else None,
        "notify_iso": notify_iso,
        "latency_ms": latency_ms,
    }
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")

    if latency_ms is not None:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ #{block_height} lat={latency_ms:.0f} ms")
    else:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️  #{block_height} sin notify emparejado (timeout 15s)")


def on_message(ws, message):
    try:
        data = json.loads(message)
    except Exception:
        return
    block = data.get("block")
    if not block or "height" not in block:
        return
    h = int(block["height"])
    bh = block.get("id")
    t = time.time()
    with _lock:
        _blocks[h] = (t, bh)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🚨 Bloque #{h} detectado por WS")
    record(h, bh, t)


def on_error(ws, error):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ WS error: {error}")


def on_close(ws, code, msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔌 WS cerrado ({code}): {msg}")


def on_open(ws):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🎯 LATENCY SNIPER WS conectado")
    ws.send(json.dumps({"action": "want", "data": ["blocks"]}))


def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🎯 Iniciando sniper WS. Salida: {OUTPUT_FILE}")
    backoff = 5
    while True:
        try:
            ws = websocket.WebSocketApp(
                WS_URL,
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close,
            )
            ws.run_forever(ping_interval=20, ping_timeout=10)
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ excepcion: {e}")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔁 reconectando en {backoff}s")
        time.sleep(backoff)
        backoff = min(backoff * 2, 60)


if __name__ == "__main__":
    main()
