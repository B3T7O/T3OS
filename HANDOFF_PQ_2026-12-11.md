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

## Pendiente (actualizado tras flip a ENFORCE — commit 9be2f8a)
1. ✅ ENFORCE ACTIVO (Environment=PQ_FFT_MODE=enforce verificado) — Nash bloquea con
   veredicto ML-DSA verificado; fail-closed ante sello inválido
2. Backup cifrado de claves: ~/t3os_keys_backup_YYYYMMDD.enc (openssl aes-256-pbkdf2)
   → copiar FUERA de la máquina; repetir al crear identidades nuevas
3. Rotación de proxy_events.jsonl (~7 MB/día; sellador se niega ante truncado — diseñar
   procedimiento: sellar final → archivar events+seals+state → cadena nueva)
4. Alertas Telegram: notificar DEFENSIVO-PQ, fallos de sello, servicios caídos
5. Archivar rust_mlkem/ + pq_integration/ (huérfanos desde el desacople del gate);
   XMSS del gym se queda (educativo)
6. Futuro: pq_armor → canal Stratum si algún día hay nodo propio (hoy: pool público,
   El Casco ya valida prevhash = integridad del tramo pool)

## Verificación rápida de salud
systemctl is-active t3os-ai-bridge t3os-safety-watchdog t3os-safety-brake t3os-stratum-proxy
ps aux | awk '$1=="root"' | grep -iE "t3os|teos" | grep -v grep || echo "✅ sin root"
sudo ufw status numbered
.venv/bin/python tools/verify_casco_seals.py
wc -l data/processed/pq_fft_audit.jsonl
