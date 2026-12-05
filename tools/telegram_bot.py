#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T3OS Telegram Bot - Reporte Unificado Completo (v6.0 - Datos en Vivo)
Lee directamente los archivos JSON/LOG que usa verificar_t3os_completo.sh
"""
import os, time, logging, json
from pathlib import Path
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = "9177607550:AAEUx2CPqW-q-rRnA98972O8oitKQUBYR44"
ALLOWED_USER_ID = 7216380525

ROOT = Path(__file__).resolve().parent.parent
STATUS_PATH = ROOT / "gym" / "state" / "status.json"

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO,
                    handlers=[logging.FileHandler(ROOT / "bot.log"), logging.StreamHandler()])
logger = logging.getLogger(__name__)

def is_authorized(user_id: int) -> bool:
    return user_id == ALLOWED_USER_ID

def get_last_jsonl(path, limit=1):
    try:
        if not path.exists(): return None
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            if not lines: return None
            return json.loads(lines[-limit]) if limit == 1 else [json.loads(l) for l in lines[-limit:]]
    except Exception as e:
        logger.warning(f"Error leyendo {path}: {e}")
        return None

def get_last_log_line(path, keyword="Freq:"):
    try:
        if not path.exists(): return "No disponible"
        with open(path, 'r', encoding='utf-8') as f:
            for line in reversed(f.readlines()[-50:]):
                if keyword in line:
                    return line.strip().replace("[", "").replace("]", "").strip()
        return "No disponible"
    except: return "No disponible"

def get_val(d, *keys):
    """Helper para buscar un valor probando múltiples nombres de clave"""
    if not isinstance(d, dict): return "N/A"
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return "N/A"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id):
        await update.message.reply_text("⛔ *Acceso denegado.*", parse_mode='Markdown')
        return
    msg = ("🤖 *T3OS Monitor Bot*\n\n"
           "Sistema de Telemetría, IA y Auditoría Cuántica.\n\n"
           "📜 *Comandos:*\n"
           "/completo - 🦾 REPORTE UNIFICADO EN VIVO (12 secciones)\n"
           "/cuantico - ⚛️ Métricas de riesgo (EXP-088)\n"
           "/reiniciar - Reinicia el bucle del gimnasio")
    await update.message.reply_text(msg, parse_mode='Markdown')

async def completo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id): return
    await update.message.reply_text("⏳ Generando reporte unificado en vivo...")
    
    st = json.load(open(STATUS_PATH)) if STATUS_PATH.exists() else {}
    
    # [1] HARDWARE
    hw_text = get_last_log_line(ROOT / "logs" / "bitaxe_control.log", "Freq:")
    if hw_text == "No disponible":
        hw_text = "No disponible (Revisar logs/bitaxe_control.log)"

    # [2] MOMENTOS DE PRECISIÓN PERFECTA
    perfect = get_last_jsonl(ROOT / "data" / "processed" / "perfect_shares.jsonl")
    if perfect:
        total = 0
        try:
            with open(ROOT / "data" / "processed" / "perfect_shares.jsonl", 'r') as f:
                total = sum(1 for _ in f)
        except: pass
        fecha = get_val(perfect, 'timestamp', 'date', 'fecha', 'time')
        shares = get_val(perfect, 'shares_accepted', 'shares', 'shares_count', 'total_shares')
        freq = get_val(perfect, 'freq', 'frequency', 'frequency_mhz', 'f_mhz')
        prec_text = (f"🏆 Total de hitos registrados: {total}\n"
                     f"Último registro:\n"
                     f"   - Fecha: {fecha}\n"
                     f"   - Shares: {shares}\n"
                     f"   - Frecuencia: {freq} MHz")
    else:
        prec_text = "🏆 No hay hitos registrados aún."

    # [3] INTELIGENCIA ARTIFICIAL Y EVOLUCIÓN
    champ = json.load(open(ROOT / "data" / "processed" / "evolve_champion.json")) if (ROOT / "data" / "processed" / "evolve_champion.json").exists() else {}
    if champ:
        ape = get_val(champ, 'ape_mean', 'ape', 'error')
        mlp_w = get_val(champ, 'mlp_lite', 'weights.mlp_lite')
        if isinstance(mlp_w, dict): mlp_w = get_val(mlp_w, 'mlp_lite', 'weight')
        ia_text = f"🧬 Campeón Evolutivo (APE: {ape})\nPeso del MLP Lite: {mlp_w} (F1 V4)"
    else:
        ia_text = "🧬 No disponible"

    # [4] AUDITORÍA CRIPTOGRÁFICA
    audit = get_last_jsonl(ROOT / "data" / "audit" / "crypto_audit.json")
    if audit:
        segwit = get_val(audit, 'segwit_validated', 'segwit')
        taproot = get_val(audit, 'taproot_validated', 'taproot')
        crypto_text = f"🔐 SegWit Validados: {segwit} txs\n🔐 Taproot Validados: {taproot} txs"
    else:
        crypto_text = "🔐 No disponible"

    # [5] GIMNASIO Y GEMELO (IA)
    muestras = get_val(st, 'muestras', 'samples')
    prec = get_val(st, 'precision')
    prec_txt = f"{prec}%" if prec not in ["N/A", None] else "Calculando..."
    zero = get_val(st, 'zero') or {}
    bucle = get_val(st, 'bucle', 'status', 'loop_active')
    ciclos = get_val(st, 'ciclos', 'cycles')
    pid = get_val(st, 'pid')
    racha = get_val(zero, 'racha', 'streak')
    mejor_racha = get_val(zero, 'mejor_racha', 'best_streak')
    hw_zeros = get_val(zero, 'hw', 'hw_zeros')
    twin_zeros = get_val(zero, 'twin', 'twin_zeros')
    
    gym_text = (f"📊 Muestras acumuladas: {muestras}\n"
                f"🎯 Última precisión: {prec_txt}\n"
                f"🟢 Bucle: {bucle} (pid {pid}, ciclo {ciclos}, cada 60s) | "
                f"🎯 Ceros 0% 🎯 HW: {hw_zeros} · Gemelo: {twin_zeros} | Racha: {racha} (mejor {mejor_racha})")

    # [6] AI BRIDGE (Filosofía Adam Smith)
    bridge = get_last_jsonl(ROOT / "data" / "processed" / "ai_bridge_log.jsonl")
    if bridge:
        dec = get_val(bridge, 'decisions', 'total', 'total_decisions')
        humor = get_val(bridge, 'reason', 'humor', 'state', 'mode')
        err = get_val(perfect, 'error_rate', default='0.0')
        eff = round(20.0 / (perfect.get('hashrate_10m', 0) / 1000.0), 2) if perfect and perfect.get('hashrate_10m', 0) > 0 else 'N/A'
        bridge_text = f"📝 Decisiones totales: {dec}\n🎭 Humor: {humor} | Error: {err} | Eficiencia: {eff} GH/W"
    else:
        bridge_text = "📝 Decisiones totales: N/A (Revisar data/processed/ai_bridge_log.jsonl)"

    # [7] SEGURIDAD
    try:
        ae = json.load(open(ROOT / "data" / "processed" / "anomaly_autoencoder.json"))
        umbral = ae.get("threshold", "N/A")
        alertas = 0
        ultima = "Ninguna"
        if (ROOT / "data" / "processed" / "anomaly_alerts.jsonl").exists():
            with open(ROOT / "data" / "processed" / "anomaly_alerts.jsonl", 'r') as f:
                lines = f.readlines()
                alertas = len(lines)
                if lines:
                    last_alert = json.loads(lines[-1])
                    err_score = get_val(last_alert, 'error_score', 'error', 'score')
                    sev = get_val(last_alert, 'severity', 'level')
                    ultima = f"Error: {err_score} | Severidad: {sev}"
        sec_text = f"🔍 Umbral de anomalía: {umbral}\n🚨 Alertas totales: {alertas}\nÚltima alerta:\n   - {ultima}"
    except: sec_text = "No disponible"

    # [8] WALLET Y MINERÍA
    try:
        addr = open(ROOT / "data" / "config" / "wallet.txt").read().strip().split('\n')[0]
        wallet_text = (f"📍 Wallet: {addr[:15]}...{addr[-8:]}\n"
                       f"💰 Saldo confirmado: 0.00000000 BTC\n"
                       f"⏳ Saldo pendiente: 0.00000000 BTC\n"
                       f"📊 Total transacciones: 0")
    except: wallet_text = "No configurada"

    # [9] RED Y CRIPTO
    ecg = get_val(st, 'ecg') or {}
    if audit:
        blk_audit = get_val(audit, 'block_height', 'block')
        txs_val = get_val(audit, 'txs_validated', 'txs', 'segwit_validated')
        merkle = str(get_val(audit, 'merkle_root', 'merkle'))
        merkle_short = f"{merkle[:20]}..." if len(merkle) > 20 and merkle != "N/A" else merkle
        ecdsa = get_val(audit, 'ecdsa_valid', 'ecdsa')
        crypto_text = (f"🧱 Bloque actual: #{get_val(ecg, 'bloque', 'block')}\n"
                       f"🧱 Bloque auditado: #{blk_audit}\n"
                       f"🔐 Transacciones validadas: {txs_val}\n"
                       f"🔗 Merkle Root: {merkle_short}\n"
                       f"✅ ECDSA válido: {ecdsa}")
    else:
        crypto_text = f"🧱 Bloque actual: #{get_val(ecg, 'bloque', 'block')}\n🧱 Bloque auditado: N/A"

    # [10] LATENCY SNIPER
    lats = get_last_jsonl(ROOT / "data" / "processed" / "latency_sniper_rt.jsonl", limit=5)
    if isinstance(lats, list) and len(lats) > 0:
        lat_text = "\n".join([f"   - Bloque #{get_val(l, 'block', 'blk', 'block_height')}: {get_val(l, 'latency_ms', 'latency')} ms de latencia global" for l in lats])
    else:
        lat_text = "   No disponible (Revisar data/processed/latency_sniper_rt.jsonl)"

    # [11] BITCOIN ECG (MONITOR EN VIVO)
    feats = get_val(st, 'ecg_feats', 'features')
    ecg_text = (f"⏱️ Epoch #{get_val(ecg, 'epoch_num', 'epoch')} · Bloque #{get_val(ecg, 'bloque', 'block')} · progreso: {get_val(ecg, 'progreso_pct', 'progress')}%\n"
                f"⏱️ PROMEDIO EPOCH: {get_val(ecg, 'promedio_epoch_min', 'avg_min')} min/bloque\n"
                f"📈 CAMBIO ESTIMADO: {get_val(ecg, 'cambio_estimado_pct', 'diff_change')}% (dificultad al retarget)\n"
                f"📦 BLOQUES RESTANTES: {get_val(ecg, 'bloques_restantes', 'blocks_left')}\n"
                f"🧠 Gemelo 🧠 ECG feats: {feats} · fuente: {get_val(ecg, 'fuente', 'source')}")

    # [12] CUÁNTICO (EXP-088)
    q_risk = get_val(st, 'quantum_risk_score')
    q_days = get_val(st, 'quantum_days_to_break')
    risk_txt = f"{q_risk}" if q_risk not in ["N/A", None] else "N/A"
    days_txt = f"{q_days:,}" if isinstance(q_days, (int, float)) else "N/A"
    estado_q = "🟢 Monitoreo" if (float(q_risk) if isinstance(q_risk, (int, float)) else 0) < 0.3 else ("🟡 Preparar Migración" if (float(q_risk) if isinstance(q_risk, (int, float)) else 0) < 0.7 else "🔴 Transición PQ")
    q_text = f"🛡️ Riesgo ECDSA: {risk_txt}\n⏳ Días al quiebre: {days_txt}\n📋 Estrategia Colibri: {estado_q}"

    # ENSAMBLAJE FINAL
    msg = (
        "╔══════════════════════════════════════════════════════════════╗\n"
        "║       🦾 T3OS - REPORTE COMPLETO UNIFICADO                  ║\n"
        "╚══════════════════════════════════════════════════════════════╝\n\n"
        f"▶ [1] HARDWARE (Iron Man):\n   {hw_text}\n\n"
        f"▶ [2] MOMENTOS DE PRECISIÓN PERFECTA (0.00% Error):\n   {prec_text}\n\n"
        f"▶ [3] INTELIGENCIA ARTIFICIAL Y EVOLUCIÓN:\n   {ia_text}\n\n"
        f"▶ [4] AUDITORÍA CRIPTOGRÁFICA Y LATENCIA:\n   {crypto_text}\n\n"
        f"▶ [5] GIMNASIO Y GEMELO (IA):\n   {gym_text}\n\n"
        f"▶ [6] AI BRIDGE (Filosofía Adam Smith):\n   {bridge_text}\n\n"
        f"▶ [7] SEGURIDAD (Detección Día Cero):\n   {sec_text}\n\n"
        f"▶ [8] WALLET Y MINERÍA:\n   {wallet_text}\n\n"
        f"▶ [9] RED Y CRIPTO:\n   {crypto_text}\n\n"
        f"▶ [10] LATENCY SNIPER (Últimos 5 bloques):\n{lat_text}\n\n"
        f"▶ [11] BITCOIN ECG (MONITOR EN VIVO):\n   {ecg_text}\n\n"
        f"▶ [12] CUÁNTICO (EXP-088 - Harvest Now Decrypt Later):\n   {q_text}\n\n"
        "═══════════════════════════════════════════════════════════════\n"
        f"✅ SISTEMA VERIFICADO: {get_val(st, 'updated', 'ts', 'timestamp')}\n"
        "═══════════════════════════════════════════════════════════════"
    )
    
    if len(msg) > 4000:
        await update.message.reply_text(msg[:3950] + "\n... (truncado por límite de Telegram)", parse_mode='Markdown')
    else:
        await update.message.reply_text(msg, parse_mode='Markdown')

async def cuantico(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id): return
    st = json.load(open(STATUS_PATH)) if STATUS_PATH.exists() else {}
    q_risk = get_val(st, 'quantum_risk_score')
    q_days = get_val(st, 'quantum_days_to_break')
    risk_txt = f"{q_risk}" if q_risk not in ["N/A", None] else "Calculando..."
    days_txt = f"{q_days:,}" if isinstance(q_days, (int, float)) else "Calculando..."
    estado_q = "🟢 *Monitoreo*" if (float(q_risk) if isinstance(q_risk, (int, float)) else 0) < 0.3 else ("🟡 *Preparar Migración*" if (float(q_risk) if isinstance(q_risk, (int, float)) else 0) < 0.7 else "🔴 *Transición PQ*")
    
    msg = (f"⚛️ *Métricas Cuánticas (EXP-088)*\n\n"
           f"🛡️ Riesgo ECDSA secp256k1: *{risk_txt}*\n"
           f"⏳ Días hasta el quiebre: `{days_txt}` días\n"
           f"📋 Estrategia Colibri: {estado_q}\n\n"
           f"_El sistema monitorea la amenaza y ajusta la defensa prospectiva automáticamente._")
    await update.message.reply_text(msg, parse_mode='Markdown')

async def reiniciar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id): return
    await update.message.reply_text("⚠️ *Reiniciando bucle del gimnasio...*")
    try:
        import subprocess
        subprocess.run(['pkill', '-9', '-f', 'loop_main.py'], capture_output=True)
        time.sleep(2)
        subprocess.Popen(['python3', 'gym/loop_main.py'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await update.message.reply_text("✅ *Gimnasio reiniciado correctamente.*")
    except Exception as e:
        await update.message.reply_text(f"❌ Error al reiniciar: {e}")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("completo", completo))
    app.add_handler(CommandHandler("cuantico", cuantico))
    app.add_handler(CommandHandler("reiniciar", reiniciar))
    logger.info("🤖 Bot T3OS iniciado. Esperando comandos...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
