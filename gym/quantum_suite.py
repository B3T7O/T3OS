#!/usr/bin/env python3
"""
gym/quantum_suite.py  (EXP-086)
Ejercicio ligero del gimnasio: comprueba que los experimentos de Quantum Colibri
siguen funcionando (autoverificacion), SIN tocar los datos del gemelo.

  python3 gym/quantum_suite.py                       # ejecuta siempre
  python3 gym/quantum_suite.py --min-interval 24     # solo si el ultimo resultado tiene > 24 h
Salidas (rutas relativas a la raiz del repo):
  gym/data/quantum_suite.json    ultimo resultado (lo lee el bot con /quantum)
  gym/data/gym_quantum.jsonl     historial: una linea por ejecucion
Siempre termina con codigo 0 para no romper el bucle del gimnasio.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "gym/data/quantum_suite.json"
OUT_LOG = ROOT / "gym/data/gym_quantum.jsonl"


def _load(name, path):
    if not Path(path).exists():
        return None
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _timed(fn):
    buf, t0 = io.StringIO(), time.perf_counter()
    try:
        with contextlib.redirect_stdout(buf):
            ok, detail = fn()
    except Exception as e:  # un fallo no debe tumbar al resto
        ok, detail = False, f"{type(e).__name__}: {e}"
    return {"ok": bool(ok), "ms": round((time.perf_counter() - t0) * 1000), "detail": detail}


def build_experiments(qc, pq):
    def shor_ecdlp():
        e = qc.ShorExpert()
        d = random.randint(2, e.r - 1)
        return e.attack(d) == d, f"orden r={e.r}"

    def grover():
        for _ in range(3):  # Grover acierta ~99.8%: 3 intentos evitan falsas alarmas
            if qc.GroverExpert(n_qubits=12, difficulty=2).attack() is not None:
                return True, "solucion medida"
        return False, "sin solucion en 3 intentos"

    def shor_factor():
        res = {}
        for n in (15, 21, 35):
            pr = qc.ShorFactorExpert().attack(n)
            if not pr or pr[0] * pr[1] != n or not 1 < pr[0] < n:
                return False, f"fallo con N={n}"
            res[n] = sorted(pr)
        return True, str(res)

    def xmss():
        x = qc.XMSS(height=3)
        pk, sigs = x.public_key, []
        for i in range(3):
            m = f"gym {i}".encode()
            sigs.append((m, x.sign(m)))
        good = all(qc.XMSS.verify(pk, m, s) for m, s in sigs)
        bad = qc.XMSS.verify(pk, sigs[0][0] + b"!", sigs[0][1]) or qc.XMSS.verify(pk, sigs[1][0], sigs[0][1])
        return good and not bad, f"firma {qc.XMSS.sig_size(sigs[0][1])} B"

    def lamport():
        o = qc.LamportOTS()
        s = o.sign(b"gym")
        return qc.LamportOTS.verify(o.pk, b"gym", s) and not qc.LamportOTS.verify(o.pk, b"otro", s), "ok"

    def riemann():
        qc.RiemannExpert().attack(20000)
        return True, "pi(x) vs li(x)"

    ex = {"shor_ecdlp": shor_ecdlp, "grover": grover, "shor_factor": shor_factor,
          "xmss": xmss, "lamport": lamport, "riemann": riemann}

    if pq is not None:
        def tx_report():
            rep = pq.build(1, 2)
            rows = rep["rows"]
            pqr = [r for r in rows if r["pq_safe"]]
            ok = rows[0]["vsize"] == 141
            return ok, (f"ECDSA {rows[0]['vsize']} vB | PQ desde {min(r['vsize'] for r in pqr)} "
                        f"hasta {max(r['vsize'] for r in pqr)} vB")
        ex["tx_report"] = tx_report
    return ex


def run_suite():
    qc = _load("qc4", ROOT / "gym/quantum_colibri_router_v4.py")
    if qc is None:
        return {"ok": False, "passed": 0, "total": 0, "experiments": {},
                "error": "falta gym/quantum_colibri_router_v4.py"}
    pq = _load("pq_tx_report", ROOT / "tools/pq_tx_report.py")
    results = {name: _timed(fn) for name, fn in build_experiments(qc, pq).items()}
    passed = sum(r["ok"] for r in results.values())
    return {"ok": passed == len(results), "passed": passed, "total": len(results), "experiments": results}


def write_outputs(summary, json_path=OUT_JSON, log_path=OUT_LOG):
    summary = dict(summary, ts=time.time(), generated=time.strftime("%Y-%m-%d %H:%M:%S"))
    json_path, log_path = Path(json_path), Path(log_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = json_path.with_name(json_path.name + ".tmp")
    tmp.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, json_path)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": summary["ts"], "generated": summary["generated"], "ok": summary["ok"],
                            "passed": summary["passed"], "total": summary["total"]}) + "\n")
    return summary


def is_fresh(hours, json_path=OUT_JSON):
    try:
        ts = json.loads(Path(json_path).read_text())["ts"]
        return hours > 0 and (time.time() - ts) < hours * 3600
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-interval", type=float, default=0, help="horas minimas entre ejecuciones")
    a = ap.parse_args()
    if is_fresh(a.min_interval):
        print(f"[quantum_suite] resultado reciente (< {a.min_interval:g} h): se omite.")
        return 0
    s = write_outputs(run_suite())
    print(f"[quantum_suite] {s['generated']} -> {s['passed']}/{s['total']} ejercicios OK"
          + ("" if s["ok"] else "  *** HAY FALLOS ***"))
    for name, r in s["experiments"].items():
        print(f"  {'OK   ' if r['ok'] else 'FALLO'} {name:12s} {r['ms']:6d} ms  {r['detail']}")
    if s.get("error"):
        print("  ERROR:", s["error"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
