"""EXP-087 (en el gemelo) · busqueda del punto Nash por rejilla sobre (MHz, mV).

Entrena CONTRA el gemelo, NUNCA contra la Bitaxe. Salidas:
  gym/data/nash_episodes.jsonl  (auditoria por corrida)
  gym/experts/nash_best.json    (setpoint ganador: utilidad media, desempate J/TH)
Este archivo NO aplica nada al hardware: application vive en 87.7 (sombra -> vivo).

Uso:  python3 gym/train_nash.py --min-interval 24      (mismo patron de quantum_suite)
      python3 gym/train_nash.py --episodes 12 --horizon 900
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from gym.env_twin import BitaxeTwinEnv  # noqa: E402


def ran_recently(hours):
    stamp = BASE / "gym" / "data" / ".nash_last_run"
    if stamp.exists() and (time.time() - stamp.stat().st_mtime) < hours * 3600:
        return True
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.touch()
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-interval", type=float, default=0.0, help="horas entre corridas")
    ap.add_argument("--episodes", type=int, default=8)
    ap.add_argument("--horizon", type=int, default=900)
    a = ap.parse_args()
    if a.min_interval > 0 and ran_recently(a.min_interval):
        print("[nash] throttle activo (menos de %.1f h desde la ultima corrida)" % a.min_interval)
        return

    env = BitaxeTwinEnv(horizon=a.horizon)
    results = []
    for f, v in env.action_grid:
        rs, jths, povers = [], [], []
        for _ in range(a.episodes):
            env.reset(t_init=random.uniform(30.0, 45.0))
            R = 0.0
            while True:
                _, r, done, info = env.step(f, v)
                R += r
                povers.append(info["P_over"])
                if done:
                    jths.append(info["J_TH"])
                    break
            rs.append(R)
        results.append(dict(
            MHz=f, mV=v,
            utilidad=round(sum(rs) / len(rs), 3),
            J_TH=round(sum(jths) / len(jths), 3),
            P_over_medio=round(sum(povers) / len(povers), 6),
        ))

    out = BASE / "gym" / "data" / "nash_episodes.jsonl"
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict(ts=time.strftime("%Y-%m-%dT%H:%M:%S"), resultados=results)) + "\n")

    # regla de seleccion 087.3: max utilidad, desempate MENOR J/TH (menos joules por terahash)
    best = sorted(results, key=lambda d: (d["utilidad"], -d["J_TH"]))[-1]
    (BASE / "gym" / "experts" / "nash_best.json").write_text(
        json.dumps(best, indent=2), encoding="utf-8")
    print(f"[nash] mejor setpoint: {best['MHz']} MHz @ {best['mV']} mV | "
          f"utilidad {best['utilidad']} | J/TH {best['J_TH']} | acciones evaluadas {len(results)}")


if __name__ == "__main__":
    main()
