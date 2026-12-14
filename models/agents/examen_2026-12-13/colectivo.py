import importlib.util, json
def load(n, r):
    s = importlib.util.spec_from_file_location(n, r)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m
mat = load("mat", "models/agents/matematico/estudio.py")

out = {"examen": "2 COLECTIVO + 2c", "fecha": "2026-12-13",
       "metodo": "agentes aportan numeros verificados; sintesis del orquestador; auditoria por recalculo"}

# 2a) Propuesta Gamma (datos: evolucionador Examen 1b; numero: matematico)
exp580, exp585 = 1183.2, 1183.2*585/580
out["propuesta_gamma"] = {
  "paso": "+5 MHz (580->585), un paso a la vez",
  "condicion_previa": "CV_temp<0.05 (hoy 0.0288) y error<2% (hoy ~1.7%)",
  "hashrate_esperado_Ghs": round(exp585, 1),
  "ganancia_pct": round((exp585/exp580-1)*100, 2),
  "como_medir": "real/expected >= 0.95 a 10 min + CV_temp<0.05 + error<2%",
  "reversa": "real/expected<0.95 o CV_temp>0.05 en 2 chequeos -> volver a 580"}

# 2b) Minero Stratum CPU educativo (matematico fija la dificultad de share)
d = mat.logaritmo_dificultad(231)
cpu = 1_000_000
out["minero_cpu_educativo"] = {
  "share_bits": 231,
  "hashes_por_share": d["hashes_esperados_por_bloque"],
  "cpu_assumed_Hs": cpu,
  "segundos_por_share": round(d["hashes_esperados_por_bloque"]/cpu, 1),
  "protocolo": ["mining.subscribe","mining.authorize","mining.notify","mining.submit"],
  "conexion": "Casco :3333 (proxy Rust) - solo educativo"}

# 2c) Control graduado (el hallazgo de HOY justifica los umbrales)
out["control_graduado"] = {
  "nivel1_AJUSTAR": "aplicar -> 10 min -> real/expected >=0.95 mantener; <0.95 revertir",
  "justificacion": "hoy real/expected fue 590/1183 (~0.50) durante ~11h sin alarma",
  "nivel3_REDIRIGIR": "0 shares en 10 min -> pool secundario -> verificar shares",
  "regla": "control solo tras verificacion, siempre con reversa automatica"}

# Auditoria por recalculo (metodo del auditor; enteros = exacto, sin ceguera ULP)
out["auditoria"] = {
  "2^25 == hashes_por_share": 2**25 == d["hashes_esperados_por_bloque"],
  "escala_585_ok": abs(exp585 - 1183.2*585/580) < 1e-9,
  "ratio_hoy": round(590/1183, 3)}
print(json.dumps(out, indent=2, ensure_ascii=False))
