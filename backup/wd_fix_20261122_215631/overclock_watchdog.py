#!/usr/bin/env python3
"""
Watchdog de seguridad para overclocking.
- Vigila cada 30s
- Si VRM > 82°C  → baja a 575 MHz y avisa
- Si ASIC > 65°C → baja a 575 MHz y avisa
- Si %error > 1% → baja a 575 MHz y avisa
- Nunca sube frecuencia, solo protege
"""
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BITAXE_IP = "192.168.18.45"
LOG = Path(__file__).resolve().parent.parent / "data" / "overclock_watchdog.jsonl"
VRM_LIMIT = 82.0
ASIC_LIMIT = 65.0
ERROR_LIMIT = 1.0
FREQ_SAFE = 575  # coincide con MIN_FREQ de ai_bridge

LOG.parent.mkdir(parents=True, exist_ok=True)


def log_event(kind, detail):
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "detail": detail,
    }
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"[{entry['ts'][:19]}] {kind}: {detail}", flush=True)


def get_info():
    with urllib.request.urlopen(f"http://{BITAXE_IP}/api/system/info", timeout=8) as r:
        return json.loads(r.read())


def set_freq(freq):
    payload = json.dumps({"frequency": freq}).encode()
    req = urllib.request.Request(
        f"http://{BITAXE_IP}/api/system",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="PATCH",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


def main():
    log_event("START", "Watchdog iniciado (VRM>82/ASIC>65/Error>1 → bajar a 575)")
    while True:
        try:
            i = get_info()
            freq = i.get("frequency", 0)
            vrm = i.get("vrTemp", 0) or 0
            asic = i.get("temp", 0) or 0
            err = i.get("errorPercentage", 0) or 0
            sh_ok = i.get("sharesAccepted", 0)
            sh_fail = i.get("sharesRejected", 0)
            hr = i.get("hashRate", 0)

            print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                  f"Freq={freq} HR={hr:.0f} VRM={vrm}°C ASIC={asic}°C "
                  f"Err={err:.2f}% Shares={sh_ok}/{sh_fail}", flush=True)

            alert = None
            if vrm > VRM_LIMIT:
                alert = f"VRM {vrm}°C > {VRM_LIMIT}°C"
            elif asic > ASIC_LIMIT:
                alert = f"ASIC {asic}°C > {ASIC_LIMIT}°C"
            elif err > ERROR_LIMIT:
                alert = f"Error {err:.2f}% > {ERROR_LIMIT}%"

            if alert and freq > FREQ_SAFE:
                log_event("ALERT", f"{alert} → bajando de {freq} a {FREQ_SAFE} MHz")
                try:
                    status = set_freq(FREQ_SAFE)
                    log_event("ROLLBACK", f"Frecuencia bajada a {FREQ_SAFE} MHz (status={status})")
                except Exception as e:
                    log_event("ROLLBACK_FAILED", str(e))
            elif alert and freq == FREQ_SAFE:
                log_event("ALERT_SAFE", f"{alert} (ya en {FREQ_SAFE} MHz, sin acción)")

            time.sleep(30)
        except KeyboardInterrupt:
            log_event("STOP", "Watchdog detenido por usuario")
            break
        except Exception as e:
            log_event("ERROR", str(e))
            time.sleep(30)


if __name__ == "__main__":
    main()
