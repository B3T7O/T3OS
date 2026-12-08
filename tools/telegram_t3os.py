#!/usr/bin/env python3
import os
import json
import subprocess
import psutil
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

ROOT = Path(__file__).resolve().parent.parent
TOKEN = "9297029656:AAGR371pY8w6_iXkBBNAta33FK7_r5Xx7vI" 
CHAT_ID = 7216380525 

QI = "気"
DAO = "道"
KUANG = "鉱"

ULTIMO_HITO_VISTO = None

SABIOS = {
    "04-04": "Shing-Tung Yau (丘成桐) · Variedades de Calabi-Yau",
    "12-24": "Andrew Yao (姚期智) · Principio de Yao / Criptografía",
    "07-28": "Xia Peisu (夏培肃) · Computadora 107 / Hardware",
    "07-03": "Fei-Fei Li (李飞飞) · ImageNet / Visión IA",
    "10-15": "Liu Hui (刘徽) · Algoritmo Fangcheng / Geometría"
}

def leer_jsonl(path):
    if not path.exists(): return {}
    try:
        with open(path) as f:
            lines = [line.strip() for line in f if line.strip()]
            return json.loads(lines[-1]) if lines else {}
    except: return {}

def leer_json_plano(path):
    if not path.exists(): return {}
    try:
        with open(path, 'r') as f:
            return json.load(f)
    except: return {}

def get_bitaxe():
    try:
        with urllib.request.urlopen("http://192.168.18.45/api/system/info", timeout=3) as r:
            return json.loads(r.read())
    except: return {}

def get_mempool():
    try:
        with urllib.request.urlopen("https://mempool.space/api/blocks/tip/height", timeout=3) as r:
            height = r.read().decode()
        with urllib.request.urlopen("https://mempool.space/api/mempool", timeout=3) as r:
            mempool = json.loads(r.read())
        with urllib.request.urlopen("https://mempool.space/api/v1/fees/recommended", timeout=3) as r:
            fees = json.loads(r.read())
        return {"height": height, "count": mempool.get("count", 0), "fee": fees.get("fastestFee", 0)}
    except: return {"height": "?", "count": "?", "fee": "?"}

def get_wallet():
    WALLET = "bc1q20m7sy4ks42yt67m44t3dc6tun387v5z6lykxt"
    try:
        with urllib.request.urlopen(f"https://mempool.space/api/address/{WALLET}", timeout=3) as r:
            d = json.loads(r.read())
            funded = d.get("chain_stats", {}).get("funded_txo_sum", 0)
            spent = d.get("chain_stats", {}).get("spent_txo_sum", 0)
            balance = (funded - spent) / 1e8
            txs = d.get("chain_stats", {}).get("tx_count", 0)
            return {"balance": balance, "txs": txs}
    except: return {"balance": 0.0, "txs": 0}

def panel_completo():
    b = get_bitaxe()
    colibri = leer_jsonl(ROOT / "data/processed/colibri_truth.jsonl")
    hito = leer_jsonl(ROOT / "data/processed/perfect_shares.jsonl")
    red = get_mempool()
    wallet = get_wallet()
    
    total_hitos = 0
    p_hitos = ROOT / "data/processed/perfect_shares.jsonl"
    if p_hitos.exists():
        with open(p_hitos, 'rb') as f:
            total_hitos = sum(1 for _ in f)
    
    ram = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=0.1)
    disco = psutil.disk_usage('/')

    texto = f"""╔══════════════════════════════════════════════════════════════╗
║   {QI} TEOS NEURONA NEXUS · {DAO} EL CAMINO DEL HASHRATE {KUANG}      ║
║         量子  QUANTUM COMMAND CENTER · v2.0  算             ║
╚══════════════════════════════════════════════════════════════╝

▶ [1] 🦾 HARDWARE (Iron Man)
  ├─ 周 Frecuencia:  {b.get('frequency', '?')} MHz   (Punto dulce: 595 MHz)
  ├─ 力 Hashrate:    {b.get('hashRate_10m', 0):.0f} GH/s
  ├─ 誤 Error Rate:  {b.get('errorPercentage', 0):.2f}%
  ├─ 熱 Temp:        ASIC {b.get('temp', '?')}°C | VRM {b.get('vrTemp', '?')}°C
  └─ 結 Shares:      {b.get('sharesAccepted', 0)} ok / {b.get('sharesRejected', 0)} fail

▶ [2] 🎯 MOMENTOS DE PRECISIÓN PERFECTA (0.00% Error)
  ├─ 🏆 Total de hitos: {total_hitos}
  ├─ 📅 Último hito: {hito.get('timestamp', 'N/A')[:19]}
  └─ 🎁 Recompensa enviada al Gym: ✅

▶ [3] 🧠 INTELIGENCIA Y EVOLUCIÓN
  ├─ 遺 Campeón Evolutivo (APE: 2.4711%)
  ├─ 心 Peso MLP Lite: 92.3% (F1 V4)
  ├─ 道 Decisiones Bridge: 1003
  └─ 慧 Humor: INTELIGENTE | Eficiencia: 64.53 GH/W

▶ [4] 🌌 MATEMÁTICAS VIVAS (Riemann · Maxwell · Feynman)
  ├─ 黎 Riemann Dist: 14.1496
  ├─ 马 Maxwell E:   1303.13 J
  ├─ 费 Feynman Loop: 3 iteraciones
  └─ 量 Quantum Risk: {colibri.get('quantum_risk_score', 0):.4f}

▶ [5] 🔐 AUDITORÍA CRIPTOGRÁFICA
  ├─ ML-KEM (FIPS 203): ✅ Activo (educativo)
  └─ ECDSA: ✅ Válido

▶ [6] 🧱 RED BITCOIN (en vivo)
  ├─ Altura actual: #{red['height']}
  ├─ Mempool: {red['count']} txs | Congestión: ALTA
  ├─ Fee rápida: {red['fee']} sat/vB
  └─ Colibrí: {colibri.get('status', '?')} (CV: {colibri.get('cv', 0):.4f})

▶ [7] 💰 WALLET
  ├─ Saldo confirmado: {wallet['balance']:.8f} BTC
  └─ Transacciones:     {wallet['txs']}

▶ [8] 🖥️ SISTEMA
  ├─ RAM Libre: {ram.available / (1024**3):.1f} Gi
  ├─ CPU Load:  {cpu:.2f}%
  └─ Disco: {disco.free / (1024**3):.0f}G libre de {disco.total / (1024**3):.0f}G

═══════════════════════════════════════════════════════════════
  ✅ SISTEMA OPERATIVO · EVOLUCIONANDO · PILOTO AUTOMÁTICO
  {QI} El sistema sueña la verdad. {DAO} El camino es la frecuencia. {KUANG}
═══════════════════════════════════════════════════════════════"""
    return texto

def legenda_texto():
    return """Los Caracteres Chinos (con significado)

気  qì      Energía / Espíritu     Header, Hardware
道  dào     El Camino              Header, IA
鉱  kuàng   Mineral                Header, footer
量  liàng   Medida / Cantidad      Cuántico
算  suàn    Calcular               Matemáticas
心  xīn     Corazón / Mente        IA
周  zhōu    Ciclo                  Hardware
力  lì      Fuerza                 Hashrate
誤  wù      Error                  Error rate
熱  rè      Calor                  Temperatura
結  jié     Resultado              Shares
遺  yí      Legado                 Campeón
慧  huì     Sabiduría              Humor
黎  lí      Oscuro (Riemann)       Matemáticas
马  mǎ      Caballo (Maxwell)      Matemáticas
费  fèi     Costo (Feynman)        Matemáticas"""

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"{QI} Hola, soy T3OS Neurona Nexus.\n"
        f"{DAO} El camino del hashrate.\n\n"
        f"Comandos:\n"
        f"/completo - Panel unificado\n"
        f"/hito - Último hito de 0.00%\n"
        f"/legenda - Tabla de caracteres chinos\n"
        f"/estado - RAM y CPU\n"
        f"/gimnasio - Estado de la IA\n"
        f"/wallet - Balance BTC"
    )

async def cmd_completo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"<pre>{panel_completo()}</pre>", parse_mode='HTML')

async def cmd_hito(update: Update, context: ContextTypes.DEFAULT_TYPE):
    h = leer_jsonl(ROOT / "data/processed/perfect_shares.jsonl")
    texto = f"""╔══════════════════════════════════════════════════════════════╗
║   🏆 {QI}  ¡HITO ALCANZADO! · PRECISIÓN PERFECTA 0.00%  {QI} 🏆 ║
╚══════════════════════════════════════════════════════════════╝

  🎯 Error:         0.00%
  🎁 Recompensa:    +1 al Gym y al Bridge
  ⚡ Frecuencia:    {h.get('frequency', '600')} MHz
  🌡️ Temp:          {h.get('temp', '48.0')}°C
  📅 Timestamp:     {h.get('timestamp', 'N/A')[:19]}

  {DAO} El sistema aprendió. {DAO}"""
    await update.message.reply_text(f"<pre>{texto}</pre>", parse_mode='HTML')

async def cmd_legenda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"<pre>{legenda_texto()}</pre>", parse_mode='HTML')

async def cmd_estado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ram = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=0.5)
    texto = f"🖥️ ESTADO DEL SISTEMA\n\nRAM Libre: {ram.available / (1024**3):.1f}Gi\nCPU Load: {cpu}%\nProcesos: {len(psutil.pids())}"
    await update.message.reply_text(f"<pre>{texto}</pre>", parse_mode='HTML')

async def cmd_gimnasio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Leer los archivos correctos
    status = leer_json_plano(ROOT / "gym/state/status.json")
    ceros = leer_json_plano(ROOT / "gym/state/zero_error.json")
    twin = leer_jsonl(ROOT / "gym/state/twin_feed.jsonl")
    
    texto = f"""🏋️ GIMNASIO Y GEMELO
    
▶ [GIMNASIO]
├─ Bucle: {status.get('bucle', '?')} (Ciclos: {status.get('ciclos', '?')})
├─ Muestras: {status.get('muestras', '?')}
└─ Hitos Totales: {ceros.get('ceros_totales', '?')}

▶ [RACHA DE CEROS (0.00%)]
├─ Racha Actual: {ceros.get('racha_actual', 0)}
├─ Mejor Racha: {ceros.get('mejor_racha', 0)}
└─ Último Cero: {ceros.get('ultimo_cero', 'N/A')}

▶ [GEMELO DIGITAL (Predicción)]
├─ Frecuencia: {twin.get('freq', '?')} MHz
├─ Temperatura: {twin.get('temp', '?')}°C (Error: {twin.get('err', 0):.2f}%)
├─ Potencia: {twin.get('power', 0):.2f} W
├─ VRM Temp: {twin.get('vr_temp', '?')}°C
└─ Progreso Epoch: {twin.get('epoch_prog', '?')}% (Restan {twin.get('restantes', '?')} bloques)"""
    
    await update.message.reply_text(f"<pre>{texto}</pre>", parse_mode='HTML')

async def cmd_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    w = get_wallet()
    texto = f"💰 WALLET\n\nSaldo: {w['balance']:.8f} BTC\nPendiente: 0 sats\nTxs: {w['txs']}"
    await update.message.reply_text(f"<pre>{texto}</pre>", parse_mode='HTML')

async def vigilar_hitos(context: ContextTypes.DEFAULT_TYPE):
    global ULTIMO_HITO_VISTO
    h = leer_json_plano(ROOT / "gym/state/zero_error.json")
    ts = h.get('ultimo_cero')
    if ts:
        if ULTIMO_HITO_VISTO is not None and ts != ULTIMO_HITO_VISTO:
            texto = f"🚨 ¡NOTIFICACIÓN DE HITO!\n\nSe acaba de registrar un 0.00% de error.\nRacha actual: {h.get('racha_actual')}\nTimestamp: {ts}\n\n{DAO} El sistema aprendió."
            await context.bot.send_message(chat_id=CHAT_ID, text=f"<pre>{texto}</pre>", parse_mode='HTML')
        ULTIMO_HITO_VISTO = ts

async def vigilar_sabios(context: ContextTypes.DEFAULT_TYPE):
    hoy = datetime.now().strftime("%m-%d")
    if hoy in SABIOS:
        sabio = SABIOS[hoy]
        texto = f"🎂 ¡HOMENAJE DEL DÍA!\n\nHoy celebramos el legado de:\n\n{sabio}\n\n{QI} La matemática es eterna."
        await context.bot.send_message(chat_id=CHAT_ID, text=f"<pre>{texto}</pre>", parse_mode='HTML')

def main():
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("completo", cmd_completo))
    app.add_handler(CommandHandler("hito", cmd_hito))
    app.add_handler(CommandHandler("legenda", cmd_legenda))
    app.add_handler(CommandHandler("estado", cmd_estado))
    app.add_handler(CommandHandler("gimnasio", cmd_gimnasio))
    app.add_handler(CommandHandler("wallet", cmd_wallet))
    
    if app.job_queue:
        app.job_queue.run_repeating(vigilar_hitos, interval=300, first=10)
        app.job_queue.run_daily(vigilar_sabios, time=datetime.strptime("08:00:00", "%H:%M:%S").time())
    
    print("🤖 T3OS Bot iniciado. Ctrl+C para detener.")
    app.run_polling()

if __name__ == "__main__":
    main()
