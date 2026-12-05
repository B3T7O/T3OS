#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================
 Bitaxe Guardian v1.0 - Guardián de comunicación Stratum
 Para Bitaxe Gamma 602 con proxy local (WSL/Linux)
================================================================
¿Qué hace?
  1. Consulta la API de AxeOS de tu Bitaxe cada N segundos
     (hashrate, shares aceptados/rechazados, pool activo, temp)
  2. Verifica que tu proxy local siga escuchando en su puerto
  3. Si el proxy se cae, lo reinicia automáticamente (opcional)
  4. Avisa si no llegan shares nuevos (comunicación caída)
  5. Guarda todo en un log con fecha y hora

Uso básico:
    python3 bitaxe_guardian.py

Uso completo:
    python3 bitaxe_guardian.py \
        --ip 192.168.18.45 \
        --intervalo 30 \
        --proxy-port 34255 \
        --proxy-cmd "cargo run --release -p translator_sv2 -- -c config.toml" \
        --proxy-cwd ~/teos-neurona-nexus/tools/stratum_proxy/sv2-apps

Dejar corriendo en segundo plano:
    nohup python3 bitaxe_guardian.py > guardian.out 2>&1 &

Requisitos: solo Python 3 (ya viene en Ubuntu/WSL). Sin paquetes extra.
================================================================
"""

import argparse
import json
import logging
import socket
import subprocess
import sys
import time
import urllib.request

PROCESO_PROXY = None  # referencia global al proceso del proxy


# ----------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------
def configurar_log(archivo):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(archivo, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def api_bitaxe(ip, timeout=5):
    """Consulta /api/system de AxeOS. Devuelve un dict o None si falla."""
    url = f"http://{ip}/api/system"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        logging.warning(f"Sin respuesta de la API del Bitaxe ({ip}): {e}")
        return None


def puerto_abierto(host, puerto, timeout=3):
    """True si algo está escuchando en host:puerto."""
    try:
        with socket.create_connection((host, puerto), timeout=timeout):
            return True
    except OSError:
        return False


def reiniciar_proxy(comando, cwd):
    """Mata cualquier instancia previa y relanza el proxy."""
    global PROCESO_PROXY
    logging.info(f"Reiniciando proxy: {comando}")
    subprocess.run(["pkill", "-f", comando.split()[0]], check=False)
    time.sleep(1)

    if PROCESO_PROXY and PROCESO_PROXY.poll() is None:
        PROCESO_PROXY.terminate()
        try:
            PROCESO_PROXY.wait(timeout=5)
        except subprocess.TimeoutExpired:
            PROCESO_PROXY.kill()

    try:
        salida = open("proxy_stdout.log", "ab")
        PROCESO_PROXY = subprocess.Popen(
            comando.split(), cwd=cwd,
            stdout=salida, stderr=subprocess.STDOUT,
        )
        logging.info(f"Proxy relanzado (PID {PROCESO_PROXY.pid})")
    except Exception as e:
        logging.error(f"No se pudo relanzar el proxy: {e}")


# ----------------------------------------------------------------
# Programa principal
# ----------------------------------------------------------------
def principal():
    parser = argparse.ArgumentParser(
        description="Guardián de comunicación Stratum para Bitaxe Gamma 602"
    )
    parser.add_argument("--ip", default="192.168.18.45",
                        help="IP de tu Bitaxe (default: 192.168.18.45)")
    parser.add_argument("--intervalo", type=int, default=30,
                        help="Segundos entre chequeos (default: 30)")
    parser.add_argument("--proxy-port", type=int, default=34255,
                        help="Puerto donde debe escuchar tu proxy (default: 34255)")
    parser.add_argument("--proxy-host", default="127.0.0.1",
                        help="Host del proxy (default: 127.0.0.1)")
    parser.add_argument("--proxy-cmd", default=None,
                        help='Comando para relanzar el proxy, entre comillas. '
                             'Ej: "cargo run --release -p translator_sv2 -- -c config.toml"')
    parser.add_argument("--proxy-cwd", default=".",
                        help="Carpeta donde corre el proxy (default: actual)")
    parser.add_argument("--log", default="bitaxe_guardian.log",
                        help="Archivo de log (default: bitaxe_guardian.log)")
    args = parser.parse_args()

    configurar_log(args.log)
    logging.info("=" * 50)
    logging.info("   Bitaxe Guardian iniciado")
    logging.info(f"   Bitaxe : http://{args.ip}")
    logging.info(f"   Proxy  : {args.proxy_host}:{args.proxy_port}")
    logging.info(f"   Cada   : {args.intervalo} segundos")
    logging.info("=" * 50)

    fallos_api = 0
    fallos_proxy = 0
    shares_previos = None
    FALLOS_MAX = 3  # reiniciar proxy tras 3 chequeos fallidos seguidos

    try:
        while True:
            # ---- 1. Estado del Bitaxe ----
            datos = api_bitaxe(args.ip)
            if datos is None:
                fallos_api += 1
                logging.warning(f"Fallo de API #{fallos_api} - ¿Bitaxe apagado o WiFi caído?")
            else:
                fallos_api = 0
                hash_actual = datos.get("hashRate", "?")
                shares_ok = datos.get("sharesAccepted", "?")
                shares_bad = datos.get("sharesRejected", "?")
                pool = datos.get("stratumURL", "?")
                temp = datos.get("temp", "?")
                logging.info(
                    f"Hash {hash_actual} GH/s | Shares ✓{shares_ok} ✗{shares_bad} "
                    f"| Pool: {pool} | {temp}°C"
                )
                # Aviso de comunicación muerta: shares estancados
                if shares_previos is not None and shares_ok == shares_previos:
                    logging.warning(
                        "Sin shares nuevos desde el último chequeo -> "
                        "la comunicación con el pool puede estar caída. "
                        "Revisa que el Pool config tenga IP real (no 192.168.18.X)"
                    )
                shares_previos = shares_ok

            # ---- 2. Estado del proxy ----
            if args.proxy_port:
                if puerto_abierto(args.proxy_host, args.proxy_port):
                    if fallos_proxy > 0:
                        logging.info("Proxy respondió de nuevo ✔")
                    fallos_proxy = 0
                else:
                    fallos_proxy += 1
                    logging.warning(
                        f"Puerto {args.proxy_port} no responde (fallo #{fallos_proxy})"
                    )
                    if fallos_proxy >= FALLOS_MAX and args.proxy_cmd:
                        reiniciar_proxy(args.proxy_cmd, args.proxy_cwd)
                        fallos_proxy = 0

            time.sleep(args.intervalo)

    except KeyboardInterrupt:
        logging.info("Detenido por el usuario (Ctrl+C). ¡Nos vemos!")


if __name__ == "__main__":
    principal()
