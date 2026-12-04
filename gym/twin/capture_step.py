"""EXP-086.1 · captura del experimento Dirac: pollea la Bitaxe cada 2s.

Protocolo (15 min, bajando frecuencia SOLO hacia abajo = seguro):
  1. ten BITAXE_IP en el entorno o en .env  (nunca escrito dentro de este archivo)
  2. arranca:  python3 gym/twin/capture_step.py gym/data/dirac_step.jsonl 900
  3. reinicia la Bitaxe (arranque en frio = escalon natural de calentamiento)
  4. al minuto ~6 BAJA la frecuencia un paso en AxeOS (p.ej. 580 -> 550)
  5. al terminar: python3 gym/twin/calibrate.py --file gym/data/dirac_step.jsonl
     -> el calibrador solo detecta power/frequency y reporta tau/gain MEDIDOS.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path


def bitaxe_ip():
    ip = os.environ.get("BITAXE_IP")
    if ip:
        return ip.strip()
    envf = Path(__file__).resolve().parent.parent.parent / ".env"
    if envf.exists():
        for line in envf.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("BITAXE_IP="):
                return s.split("=", 1)[1].strip()
    raise SystemExit("BITAXE_IP no definido: exportalo o ponlo en .env (nunca en el codigo)")


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("gym/data/dirac_step.jsonl")
    dur = int(sys.argv[2]) if len(sys.argv) > 2 else 900
    ip = bitaxe_ip()
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    n = 0
    print(f"[dirac] capturando http://{ip}/api/system/info cada 2s por {dur}s -> {out}")
    while time.time() - t0 < dur:
        try:
            with urllib.request.urlopen(f"http://{ip}/api/system/info", timeout=4) as r:
                d = json.loads(r.read())
            rec = {"ts": time.time(), "fisica": {
                "temp": d.get("temp"), "vrTemp": d.get("vrTemp"),
                "power": d.get("power"), "frequency": d.get("frequency"),
                "voltage": d.get("voltage")}}
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            n += 1
        except Exception as e:
            print(f"[dirac] sin respuesta ({e}); reintento")
        time.sleep(2)
    print(f"[dirac] listo: {n} muestras en {out}")


if __name__ == "__main__":
    main()
