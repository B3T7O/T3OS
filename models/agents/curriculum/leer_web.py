"""Lector de fuentes web v4: resuelve 300 Multiple Choices, cae al ingles en 404, descubre enlaces reales."""
import sys, re, urllib.request, urllib.error
from datetime import datetime, timezone
from urllib.parse import urljoin
from pathlib import Path
ROOT=Path("/home/hp_lapto1234/T3OS"); FUENTES=ROOT/"models/agents/curriculum/fuentes"
FUENTES.mkdir(parents=True, exist_ok=True)
HREF=re.compile(r'href="([^"]+)"',re.I)

def limpiar(html):
    html=re.sub(r'<script.*?</script>','',html,flags=re.S|re.I)
    html=re.sub(r'<style.*?</style>','',html,flags=re.S|re.I)
    txt=re.sub(r'<[^>]+>',' ',html)
    for a,b in (('&nbsp;',' '),('&aacute;','á'),('&eacute;','é'),('&iacute;','í'),
                ('&oacute;','ó'),('&uacute;','ú'),('&ntilde;','ñ'),('&quot;','"')):
        txt=txt.replace(a,b)
    return re.sub(r'\s+',' ',txt).strip()

def bajar(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)","Accept":"text/html,application/xhtml+xml,*/*;q=0.8","Accept-Language":"es,en;q=0.5"})
    try:
        with urllib.request.urlopen(req,timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

def decod(data):
    for enc in ("utf-8","latin-1"):
        try: return data.decode(enc)
        except UnicodeDecodeError: continue
    return data.decode("latin-1",errors="replace")

def variantes_de_300(url,cuerpo):
    out=[urljoin(url,h) for h in HREF.findall(decod(cuerpo))]
    out=[u for u in out if "hbase" in u]
    out.sort(key=lambda u:(0 if u.endswith(".es") else 1,u))
    return out

def guardar(url,txt,nombre):
    with open(FUENTES/f"{nombre}.txt","a",encoding="utf-8") as f:
        f.write(f"\n===== {datetime.now(timezone.utc).isoformat()} | {url} =====\n{txt}\n")
    print(f"OK: {len(txt)} caracteres desde {url} -> fuentes/{nombre}.txt")

def leer(url,nombre):
    vistos=set(); cola=[url]
    while cola:
        u=cola.pop(0)
        if u in vistos: continue
        vistos.add(u)
        try: code,data=bajar(u)
        except Exception as e:
            print(f"  fallo {u} -> {type(e).__name__}"); continue
        if code==200:
            txt=limpiar(decod(data))
            if len(txt)<100: print(f"  {u}: contenido muy corto"); continue
            guardar(u,txt,nombre); return True
        elif code==300:
            vs=variantes_de_300(u,data)
            print(f"  300 en {u} -> variantes: {vs}")
            cola=vs+cola
        else:
            print(f"  fallo {u} -> HTTP {code}")
            if code==404 and "/hbasees/" in u:
                alt=u.replace("/hbasees/","/hbase/",1)
                if alt not in vistos: cola.append(alt); print(f"    -> intento version inglesa: {alt}")
    print(f"ERROR: ninguna variante funciono para {url}")
    return False

def descubrir(url):
    code,data=bajar(url)
    if code!=200:
        print(f"HTTP {code} en {url}"); return
    links=sorted(set(urljoin(url,h) for h in HREF.findall(decod(data))))
    links=[u for u in links if "hbase" in u]
    print(f"{len(links)} enlaces reales en {url}:")
    for h in links: print(" ",h)

if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[1]=="descubrir":
        descubrir(sys.argv[2])
    else:
        leer(sys.argv[1], sys.argv[2] if len(sys.argv)>2 else "fuente")
