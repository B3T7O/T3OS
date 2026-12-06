#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3OS - oyente del bot: responde comandos de Telegram (solo al chat del dueno).

  /start          bienvenida + lista de comandos
  /completo       reporte unificado de 12 puntos (reusa reporte_directo)
  /hw             hardware en vivo            (seccion 1)
  /ceros          contador de ceros           (seccion 3)
  /gym            gimnasio y gemelo           (seccion 6)
  /ecg            ECG de Bitcoin              (seccion 9)
  /salud          salud T3OS                  (seccion 12)

Seguridad: ignora cualquier chat que no sea T3OS_CHAT_ID.
Token/chat_id se leen de ~/.t3os_env (nunca hardcodeados).
"""
import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "tools"))
import os

from reporte_directo import generar, poll_hw  # noqa: E402


def _creds():
    """Token/chat_id: ~/.t3os_env primero (sin comillas), os.environ de respaldo."""
    tok, cid = "", ""
    p = pathlib.Path.home() / ".t3os_env"
    try:
        if p.exists():
            for line in p.read_text().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, val = line.partition("=")
                    val = val.strip().strip('"').strip("'")
                    if k.strip() == "T3OS_BOT_TOKEN" and val and not tok:
                        tok = val
                    elif k.strip() == "T3OS_CHAT_ID" and val and not cid:
                        cid = val
    except Exception:
        pass
    if not tok:
        tok = os.environ.get("T3OS_BOT_TOKEN", "").strip()
    if not cid:
        cid = os.environ.get("T3OS_CHAT_ID", "").strip()
    return tok, cid


TOKEN, CHAT_ID = _creds()

API = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else ""

BIENVENIDA = (
    "🦾 T3OS en linea. Comandos:\n"
    "/completo - reporte unificado de 12 puntos\n"
    "/hw - hardware en vivo\n"
    "/ceros - contador de ceros\n"
    "/gym - gimnasio y gemelo\n"
    "/ecg - ECG de Bitcoin\n"
    "/salud - salud T3OS\n"
    "(cualquier otra cosa se ignora)"
)


def api(method, data, timeout=35):
    data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(f"{API}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def enviar(texto):
    api("sendMessage", {"chat_id": CHAT_ID, "text": texto[:4096]})


def completo():
    hw = poll_hw()
    secs, estado = generar(hw)
    now_s = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header = f"🦾 T3OS - REPORTE UNIFICADO (12 puntos)\n{estado} | {now_s}"
    LIM = 3800
    msgs, cur = [], ""
    for s in secs:
        cand = (cur + "\n\n" + s) if cur else s
        if len(cand) > LIM and cur:
            msgs.append(cur)
            cur = s
        else:
            cur = cand
    if cur:
        msgs.append(cur)
    out = []
    n = len(msgs)
    for i, m in enumerate(msgs):
        h = header if n == 1 else f"{header}  [{i + 1}/{n}]"
        out.append(h + "\n\n" + m + f"\n\n✅ Solo datos reales | {now_s}")
    return out


def seccion(titulo, n):
    """Devuelve UNA seccion del reporte (n = 1..12)."""
    hw = poll_hw()
    secs, estado = generar(hw)
    now_s = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if 0 <= n - 1 < len(secs):
        return f"🦾 T3OS {titulo}\n{estado} | {now_s}\n\n{secs[n - 1]}"
    return "sin dato"


def main():
    if not TOKEN or not CHAT_ID:
        print("falta T3OS_BOT_TOKEN/T3OS_CHAT_ID en ~/.t3os_env - oyente no puede arrancar",
              flush=True)
        sys.exit(1)
    offset = 0
    print(f"[{datetime.datetime.now():%F %T}] oyente T3OS activo (chat {CHAT_ID})", flush=True)
    try:
        api("deleteWebhook", {})  # cortesia: evita 409 si algun dia hubo webhook
    except Exception:
        pass
    try:
        enviar("🦾 oyente T3OS conectado - escribe /completo")
    except Exception as e:
        print(f"aviso: saludo inicial fallo: {e}", flush=True)
    while True:
        try:
            r = api("getUpdates", {"offset": offset, "timeout": 25})
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                chat = str((msg.get("chat") or {}).get("id", ""))
                if chat != str(CHAT_ID):
                    continue  # solo el dueno: ignora a extraños
                parts = (msg.get("text") or "").strip().split()
                cmd = parts[0].lower() if parts else ""
                cmd = cmd.split("@")[0]  # acepta /completo@NombreBot
                print(f"[{datetime.datetime.now():%F %T}] comando: {cmd}", flush=True)
                if cmd in ("/start", "/help"):
                    enviar(BIENVENIDA)
                elif cmd in ("/completo", "/estado", "/reporte"):
                    for m in completo():
                        enviar(m)
                elif cmd == "/hw":
                    enviar(seccion("HARDWARE", 1))
                elif cmd == "/ceros":
                    enviar(seccion("CONTADOR DE CEROS", 3))
                elif cmd == "/gym":
                    enviar(seccion("GIMNASIO Y GEMELO", 6))
                elif cmd == "/ecg":
                    enviar(seccion("BITCOIN ECG", 9))
                elif cmd == "/salud":
                    enviar(seccion("SALUD T3OS", 12))
                # otras palabras: se ignoran silenciosamente
        except Exception as e:
            print(f"[{datetime.datetime.now():%F %T}] oyente error: {e}", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()
