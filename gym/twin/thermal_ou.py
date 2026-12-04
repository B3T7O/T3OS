"""EXP-086 · Gemelo termico: proceso OU con deriva = balance de energia de Newton.

Transicion exacta del OU (dt fijo = cadencia del collector a 2s):
  T[k+1] = mu + (T[k] - mu)*a + sv*eps,   eps ~ N(0,1)
  a  = exp(-dt/tau)
  sv = sigma*sqrt((1-a^2)/(2*kappa))
  mu = t_amb + gain*power(f, v)          (Newton: deriva = equilibrio termico)
P(sobrecalentar en dt) sale en forma cerrada (gaussiana) -> guardia predictiva.
"""
import json
import math
import random
from pathlib import Path

DEFAULTS = dict(tau=45.0, gain=0.9, power_k=0.015, sigma=0.35, t_amb=25.0, t_init=25.0)


class ThermalOU:
    def __init__(self, params_path=None):
        p = dict(DEFAULTS)
        path = Path(params_path) if params_path else None
        if path and path.exists():
            try:
                p.update(json.loads(path.read_text()))
            except Exception:
                pass
        self.tau = float(p["tau"])
        self.gain = float(p["gain"])
        self.power_k = float(p["power_k"])
        self.sigma = float(p["sigma"])
        self.t_amb = float(p["t_amb"])
        self.T = float(p.get("t_init", p["t_amb"]))
        self.last_f = 580.0
        self.last_v = 1450.0

    @property
    def kappa(self):
        return 1.0 / max(self.tau, 1e-6)

    def power(self, f_mhz, v_mv):
        # P ~ k * f * V^2 (potencia dinamica CMOS) — k se calibra con logs reales
        return self.power_k * f_mhz * (v_mv / 1000.0) ** 2

    def mu(self, f_mhz, v_mv):
        return self.t_amb + self.gain * self.power(f_mhz, v_mv)

    def step(self, f_mhz, v_mv, dt=2.0):
        a = math.exp(-self.kappa * dt)
        sv = self.sigma * math.sqrt((1.0 - a * a) / (2.0 * self.kappa))
        self.last_f, self.last_v = f_mhz, v_mv
        m = self.mu(f_mhz, v_mv)
        self.T = m + (self.T - m) * a + sv * random.gauss(0.0, 1.0)
        return self.T

    def p_overheat(self, f_mhz, v_mv, dt, t_max, t_now=None):
        """P(T > t_max en dt) desde el estado actual. Forma cerrada (gaussiana)."""
        m = self.mu(f_mhz, v_mv)
        t0 = self.T if t_now is None else t_now
        a = math.exp(-self.kappa * dt)
        mean = m + (t0 - m) * a
        var = (self.sigma ** 2 / (2.0 * self.kappa)) * (1.0 - a * a)
        if var <= 1e-12:
            return 1.0 if mean > t_max else 0.0
        z = (t_max - mean) / math.sqrt(var)
        return 0.5 * math.erfc(z / math.sqrt(2.0))
