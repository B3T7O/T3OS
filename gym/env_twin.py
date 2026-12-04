"""EXP-086/087 · Entorno de entrenamiento sobre el gemelo fisico.

Interfaz reset()/step() en numpy puro (sin dependencias nuevas).
  obs    = estado del gemelo (T, paso, P_overheat a 30s)
  action = (MHz, mV)
  reward = hashrate_norm - w_T * P(sobrecalentar 30s)   [utilidades Nash 087]
  info   = J/TH integrado (desempate), T, P_over

REGLA DURA: las restricciones viven FUERA del juego (acciones invalidas
terminan el episodio). Cuando 084/087 nombren las piezas reales, reemplaza
HARD y hashrate() por core/integrity_guard.py y neurona_mlp_lite.py.
"""
import json
from pathlib import Path

from gym.twin.thermal_ou import ThermalOU

BASE = Path(__file__).resolve().parent.parent

# Limites duros — REEMPLAZAR por los de core/integrity_guard.py (una sola fuente)
HARD = dict(T_MAX=70.0, V_MIN=1000, V_MAX=1500)
try:
    from core.bitaxe_control import MIN_FREQ, MAX_FREQ
    F_MIN, F_MAX = int(MIN_FREQ), int(MAX_FREQ)
except Exception:
    F_MIN, F_MAX = 525, 590


class BitaxeTwinEnv:
    def __init__(self, params_path=None, dt=2.0, horizon=900, T_MAX=None, w_T=6.0):
        self.params_path = params_path or str(BASE / "gym" / "experts" / "twin_params.json")
        self.dt = dt
        self.horizon = horizon
        self.T_MAX = float(T_MAX if T_MAX is not None else HARD["T_MAX"])
        self.w_T = w_T
        self.action_grid = [
            (f, v) for f in range(F_MIN, F_MAX + 1, 5) for v in (1000, 1100, 1200, 1300, 1400, 1500)
        ]

    def reset(self, t_init=None):
        self.twin = ThermalOU(self.params_path)
        if t_init is not None:
            self.twin.T = float(t_init)
        self.t = 0
        self.W = 0.0          # energia J (W*dt)
        self.H_int = 0.0      # trabajo en GH*s
        return self.obs()

    def obs(self):
        p_over = self.twin.p_overheat(self.twin.last_f, self.twin.last_v, 30.0, self.T_MAX)
        return {"T": round(self.twin.T, 2), "step": self.t, "P_over": round(p_over, 6)}

    def hashrate(self, f, v):
        # PLACEHOLDER v1: ~1.8 GH/s por MHz (Gamma 602). REEMPLAZAR por el ensemble
        # (neurona_mlp_lite / neurona_ridge_live) que ya predice con ~2.2% APE.
        return 1.8 * f

    def step(self, f, v):
        if not (F_MIN <= int(f) <= F_MAX) or not (HARD["V_MIN"] <= int(v) <= HARD["V_MAX"]):
            return self.obs(), -1.0, True, {"reason": "hard_limit", "J_TH": 0.0, "P_over": 1.0}
        f, v = int(f), int(v)
        P = self.twin.power(f, v)
        H = self.hashrate(f, v)
        self.twin.step(f, v, self.dt)
        self.t += 1
        self.W += P * self.dt
        self.H_int += H * self.dt
        p_over = self.twin.p_overheat(f, v, 30.0, self.T_MAX)
        # J/TH = 1000 * W / H_GHs   (W en J/s, H_int en GH*s)
        jth = 1000.0 * self.W / self.H_int if self.H_int > 0 else 0.0
        reward = (H / 1000.0) - self.w_T * p_over
        done = (self.t >= self.horizon) or (self.twin.T > self.T_MAX)
        info = {
            "J_TH": round(jth, 3), "P_over": round(p_over, 6),
            "T": round(self.twin.T, 2), "P_W": round(P, 2),
            "razon": "horizonte" if self.t >= self.horizon else "sobre_calor",
        }
        return self.obs(), reward, done, info
