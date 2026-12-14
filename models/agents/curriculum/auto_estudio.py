"""AUTO-ESTUDIO T3OS: los agentes estudian solos, sin supervision.
  auto_estudio.py            -> estudia automaticamente TODOS los dias pendientes que existan
  auto_estudio.py --estado   -> muestra progreso sin estudiar
"""
import json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path("/home/hp_lapto1234/T3OS"); CUR=ROOT/"models/agents/curriculum"
PY=str(ROOT/".venv_sandbox/bin/python")
LOG=ROOT/"models/agents/diario/curriculum/estudio.log"
PROG=ROOT/"models/agents/diario/curriculum/progreso.jsonl"
PLAN=["dia1_cuantica","dia2_relatividad","dia3_cuantica_profunda","dia4_integrales",
 "dia5_conjeturas","dia6_funciones_especiales","dia7_riemann_estadistica","dia8_algebra_estructuras",
 "dia9_no_conmutativa","dia10_grafos","dia11_qed_qcd","dia12_fisica_continua","dia13_transistores",
 "dia14_qubits_algoritmos","dia15_rust","dia16_assembly","dia17_quake3","dia18_llms_abliteration",
 "dia19_enjambres","dia20_singularidad"]

def estudiados():
    if not LOG.exists(): return set()
    return set(re.findall(r"\] (\S+):", LOG.read_text(encoding="utf-8")))

def existentes():
    return sorted(p.stem for p in CUR.glob("dia*.py"))

def estudiar(dia):
    r=subprocess.run([PY,str(CUR/"estudiar_curriculum.py"),dia],capture_output=True,text=True)
    reg={}
    try: reg=json.loads(r.stdout[r.stdout.find("{"):])
    except Exception: pass
    ok=bool(reg.get("verificacion_global")) and r.returncode==0
    with open(PROG,"a",encoding="utf-8") as f:
        f.write(json.dumps({"ts":datetime.now(timezone.utc).isoformat(),"dia":dia,"ok":ok,
          "conf":reg.get("confianza_media"),"auditor":reg.get("auditor_ok")})+"\n")
    return ok,reg

def main():
    est=estudiados(); exi=existentes()
    if "--estado" in sys.argv:
        print(f"ESTUDIADOS: {len(est)}"); [print("  OK",d) for d in PLAN if d in est]
        print("EXISTEN SIN ESTUDIAR:", [d for d in exi if d not in est])
        print("FALTAN POR CREAR:", [d for d in PLAN if d not in exi]); return
    pend=[d for d in exi if d not in est]
    if not pend:
        print("Todo al dia. Faltan por crear:", [d for d in PLAN if d not in exi]); return
    for d in pend:
        ok,reg=estudiar(d)
        print(f"[{d}] {'OK' if ok else 'FALLO'} conf={reg.get('confianza_media')} auditor={reg.get('auditor_ok')}")
    print("Faltan por crear:", [d for d in PLAN if d not in exi])

if __name__=="__main__":
    main()
