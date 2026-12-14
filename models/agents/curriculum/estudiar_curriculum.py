"""Orquestador del curriculum. Memoria ACUMULATIVA: append, nunca borra."""
import json, math, importlib.util, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path("/home/hp_lapto1234/T3OS"); CUR=ROOT/"models/agents/curriculum"
DIA=sys.argv[1] if len(sys.argv)>1 else "dia1_cuantica"
spec=importlib.util.spec_from_file_location("mod",CUR/f"{DIA}.py"); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
artefactos=[m() for m in mod.MODULOS]

# AUDITOR: recalculo independiente + chequeo universal de coherencia
aud={}; aud_ok=None
hid=[a for a in artefactos if "balmer_3a2_nm" in a]
if hid:
    aud["balmer_3a2_nm"]=round(1239.841984/(13.6*(1/4-1/9)),1)
    aud_ok=(aud["balmer_3a2_nm"]==hid[0]["balmer_3a2_nm"])
if aud_ok is None:
    dil=[a for a in artefactos if "gamma_0.9c" in a]
    if dil:
        aud["gamma_0.9c"]=round(1/math.sqrt(1-0.9**2),4)
        aud_ok=(aud["gamma_0.9c"]==dil[0]["gamma_0.9c"])
if aud_ok is None:
    bohr=[a for a in artefactos if a["tema"]=="Bohr"]
    if bohr:
        aud["balmer_nm"]=round(1239.841984/(13.6/4-13.6/9),1)
        aud_ok=(aud["balmer_nm"]==round(bohr[0]["transicion_3a2_nm"],1))
universal=all((a["confianza"]==1.0)==bool(a["verificacion"]) for a in artefactos)
aud["coherencia_confianza_todos"]=universal
if aud_ok is None: aud_ok=universal

conf_media=round(sum(a["confianza"] for a in artefactos)/len(artefactos),3)
ver_ok=all(a["verificacion"] for a in artefactos)
registro={"ts":datetime.now(timezone.utc).isoformat(),"curriculum":DIA,
 "temas":len(artefactos),"verificacion_global":ver_ok,"confianza_media":conf_media,
 "auditor_recalculo":aud,"auditor_ok":aud_ok,
 "conceptos":[a["tema"] for a in artefactos]}

for ag in ("matematico","evolucionador","auditor"):
    p=ROOT/f"models/agents/{ag}/apuntes.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    try: mem=json.loads(p.read_text()) if p.exists() else []
    except Exception: mem=[]
    if not isinstance(mem,list): mem=[]
    mem.append({"ts":registro["ts"],"estudio":DIA,"lente":ag,
      "enfoque":"ratios y series exactas" if ag=="matematico" else
      "estabilidad de artefactos" if ag=="evolucionador" else "recalculo independiente",
      "temas":registro["conceptos"],"confianza_media":conf_media})
    p.write_text(json.dumps(mem,indent=2,ensure_ascii=False))

LOGD=ROOT/"models/agents/diario/curriculum"; LOGD.mkdir(parents=True, exist_ok=True)
with open(LOGD/"estudio.log","a") as f:
    f.write(f"[{registro['ts']}] {DIA}: {len(artefactos)} temas, verificacion={'OK' if ver_ok else 'FALLO'}, auditor={'OK' if aud_ok else 'FALLO'}, conf={conf_media}\n")
print(json.dumps(registro,indent=2,ensure_ascii=False))
