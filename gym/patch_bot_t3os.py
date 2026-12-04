#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS - Parchea el bot @T3OS para anadir al informe:
    - linea de estado REAL del Bucle + Contador de Ceros
    - nueva seccion [8] BITCOIN ECG (Monitor en Vivo)

Como funciona (seguro e idempotente):
  1. Localiza el archivo del bot por sus textos caracteristicos
     ("Muestras acumuladas", "GIMNASIO", "LATENCY", ...).
  2. Hace backup automatico:  <bot>.py.bak-ecg-<fecha>
  3. Inserta el import de gym/bot_sections.py (cargado por ruta, sin
     depender de packages) y anhade las secciones justo antes del
     return del informe.
  4. Verifica con py_compile; si algo no encaja, RESTAURA el backup y
     te imprime las instrucciones manuales.

Revertir:  python3 gym/patch_bot_t3os.py --undo
Despues del parche, REINICIA el bot (Ctrl+C y vuelve a lanzarlo).
"""
import os
import re
import shutil
import sys
import time

T3OS_DIR = os.environ.get("T3OS_DIR") or os.path.expanduser("~/T3OS")
MARKERS = ["Muestras acumuladas", "GIMNASIO", "LATENCY", "Bucle", "INACTIVO",
           "HARDWARE", "telegram", "mempool"]
SKIP_DIRS = {"venv", ".git", "__pycache__", "node_modules", "gym"}

IMPORT_BLOCK = """# === T3OS ECG patch v1 (auto) ===
import os as _os_t3
import importlib.util as _ilu_t3
try:
    _sp_t3 = _ilu_t3.spec_from_file_location(
        "t3os_bot_sections", _os_t3.path.expanduser("~/T3OS/gym/bot_sections.py"))
    _m_t3 = _ilu_t3.module_from_spec(_sp_t3)
    _sp_t3.loader.exec_module(_m_t3)
    seccion_ecg = _m_t3.seccion_ecg
    linea_gym_extra = _m_t3.linea_gym_extra
except Exception:
    seccion_ecg = None
    linea_gym_extra = None
# === fin T3OS ECG patch ===
"""


def find_bot_file():
    best, score = None, 0
    for dirpath, dirnames, filenames in os.walk(T3OS_DIR):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    src = f.read()
            except Exception:
                continue
            s = sum(1 for m in MARKERS if m in src)
            if s > score:
                best, score = p, s
    if score < 2:
        # segundo intento: *.py en el home (el bot puede vivir fuera del repo)
        home = os.path.expanduser("~")
        for fn in sorted(os.listdir(home)):
            if not fn.endswith(".py"):
                continue
            p = os.path.join(home, fn)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    src = f.read()
            except Exception:
                continue
            s = sum(1 for m in MARKERS if m in src)
            if s >= 3 and s > score:
                best, score = p, s
    return best, score


def _func_range(lines, marker_idx):
    start = None
    for i in range(marker_idx, -1, -1):
        if re.match(r"\s*def\s+\w+\s*\(", lines[i]):
            start = i
            break
    if start is None:
        return None
    base = len(re.match(r"\s*", lines[start]).group(0).replace("\t", "    "))
    end = len(lines)
    for i in range(start + 1, len(lines)):
        l = lines[i]
        if l.strip() == "":
            continue
        ind = len(l.replace("\t", "    ")) - len(l.replace("\t", "    ").lstrip())
        if ind <= base:
            end = i
            break
    return start, end


def print_manual(path, lines, idx):
    print()
    print("  NO SE PUDO INSERTAR AUTOMATICAMENTE (el backup quedo intacto).")
    print("  Hazlo a mano en 30 segundos:")
    print("    1) abre %s" % path)
    print("    2) pega este bloque arriba, junto a los otros imports:")
    print("       " + "\n       ".join(IMPORT_BLOCK.strip().splitlines()[:3]) + " ...")
    print("    3) busca la linea donde se arma/envia el informe (%s):" % ("linea %d" % (idx + 1) if idx is not None else "ver abajo"))
    lo = max(0, (idx or 0) - 3)
    hi = min(len(lines), (idx or 0) + 4)
    for i in range(lo, hi):
        print("       %5d | %s" % (i + 1, lines[i].rstrip()))
    print("    4) justo antes de ese return/send_message, pega:")
    print("         try:")
    print("             informe = informe + linea_gym_extra() + seccion_ecg()")
    print("         except Exception:")
    print("             pass")
    print("       (cambia 'informe' por el nombre real de la variable)")
    print("    5) reinicia el bot")


def patch(path):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if "T3OS ECG patch" in src:
        print("  El bot ya estaba parcheado (nada que hacer).")
        return True

    bak = path + ".bak-ecg-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(path, bak)
    print("  backup: %s" % os.path.basename(bak))

    lines = src.splitlines(True)

    # 1) import: tras el ultimo import de la cabecera
    last_imp = 0
    for i, l in enumerate(lines[:80]):
        if re.match(r"\s*(import |from )", l):
            last_imp = i
    lines.insert(last_imp + 1, IMPORT_BLOCK)

    # 2) localizar la funcion del informe y su return final
    idx = None
    for i, l in enumerate(lines):
        if "Muestras acumuladas" in l:
            idx = i
            break
    if idx is None:
        for i, l in enumerate(lines):
            if "GIMNASIO" in l:
                idx = i
                break
    ok = False
    if idx is not None:
        fr = _func_range(lines, idx)
        if fr:
            start, end = fr
            target = None  # (line_idx, modo, var)
            for i in range(end - 1, start, -1):
                m = re.match(r"(\s*)return\s+(.+?)\s*$", lines[i])
                if not m:
                    continue
                arg = m.group(2)
                if arg.startswith(("\"", "'", "f\"", "f'")):
                    continue  # return de error con literal: no tocar
                mj = re.match(r"['\"]\\\\?n['\"]\.join\((\w+)\)", arg) or \
                     re.match(r"['\"]\\n['\"]\.join\((\w+)\)", arg)
                if mj:
                    target = (i, "join", mj.group(1), m.group(1))
                    break
                if re.fullmatch(r"\w+", arg):
                    target = (i, "var", arg, m.group(1))
                    break
            if target:
                i, modo, var, indent = target
                if modo == "join":
                    ins = ("%stry:\n"
                           "%s    %s.append(linea_gym_extra())\n"
                           "%s    %s.append(seccion_ecg())\n"
                           "%sexcept Exception:\n"
                           "%s    pass\n") % (indent, indent, var, indent, var, indent, indent)
                else:
                    ins = ("%stry:\n"
                           "%s    %s = %s + linea_gym_extra() + seccion_ecg()\n"
                           "%sexcept Exception:\n"
                           "%s    pass\n") % (indent, indent, var, var, indent, indent)
                lines.insert(i, ins)
                ok = True
                print("  insertado antes de 'return %s' (linea ~%d)" % (var, i + 1))

    new_src = "".join(lines)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_src)

    # 3) verificar compilacion
    try:
        import py_compile
        py_compile.compile(path, doraise=True)
        print("  py_compile: OK")
        return True
    except Exception as e:
        print("  py_compile FALLO: %r -> restaurando backup" % e)
        shutil.copy2(bak, path)
        print_manual(path, src.splitlines(True), idx)
        return False


def undo(path):
    baks = sorted(f for f in os.listdir(os.path.dirname(path) or ".")
                  if f.startswith(os.path.basename(path) + ".bak-ecg-"))
    if not baks:
        print("  no hay backups de este parche")
        return
    latest = os.path.join(os.path.dirname(path), baks[-1])
    shutil.copy2(latest, path)
    print("  restaurado desde %s (reinicia el bot)" % baks[-1])


def main():
    args = sys.argv[1:]
    path, score = find_bot_file()
    if not path:
        print("  No encontre el archivo del bot en ~/T3OS ni en ~/.")
        print("  Ejecuta en la carpeta del bot: python3 ~/T3OS/gym/patch_bot_t3os.py")
        return
    print("  bot detectado: %s (marcadores: %d)" % (path, score))
    if "--undo" in args:
        undo(path)
        return
    if patch(path):
        print("  LISTO. Reinicia el bot para que cargue el parche.")
        print("  Al informe se le anade: linea de Bucle+Ceros y seccion [8] BITCOIN ECG.")


if __name__ == "__main__":
    print("== T3OS patch bot ==")
    main()
