# Handoff T3OS — Sesión PQ Día 2 (2026-12-12)

## Estado: SISTEMA ENDURECIDO — PQ + migración + firewall completos ✅
- Commits del día: 3840890 (sync unit), 3d85b03 (units no-root), 53dcaa7 (sellado Casco),
  b65fffb (anclas claves), + docs/FIREWALL.md
- Rama: feat/exp086-gemelo-gym (pusheada)

## Completado hoy
1. Umbral calibrado: 2.5 → 1.2 (n=200, mediana=0.955, p99=1.088) — el viejo era 2.3x el máximo histórico
2. Migración root→usuario de los 4 servicios (ai-bridge, watchdog, brake, stratum-proxy) — 0 procesos root
3. Sellado ML-DSA en cadena de proxy_events.jsonl (79K+ líneas, 161+ sellos, timer cada 5 min)
   - Tamper-test: alterar 1 carácter = detectado ✅
4. Anclas de claves PQ en git (docs/PQ_KEY_ANCHORS.md) — anti re-sello fraudulento
5. ufw activo: 3333 solo desde 172.16.0.0/12 (WSL-NAT), OpenSSH; docs/FIREWALL.md

## Pendiente
1. ENFORCE: chequear ratios diurnos (bloque python en el chat) → si n>=30 y max<1.2,
   crear systemd/t3os-ai-bridge.service.d/enforce.conf con Environment=PQ_FFT_MODE=enforce
2. Rotación de proxy_events.jsonl (~7 MB/día; el sellador detecta truncado y se niega)
3. rust_mlkem/ (jubilar vs fallback) y XMSS del gym (educativo)
4. Futuro: pq_armor → canal Stratum si algún día hay nodo propio (hoy: pool público,
   El Casco ya valida prevhash = integridad del tramo pool)

## Verificación rápida de salud
systemctl is-active t3os-ai-bridge t3os-safety-watchdog t3os-safety-brake t3os-stratum-proxy
ps aux | awk '$1=="root"' | grep -iE "t3os|teos" | grep -v grep || echo "✅ sin root"
sudo ufw status numbered
.venv/bin/python tools/verify_casco_seals.py
wc -l data/processed/pq_fft_audit.jsonl
