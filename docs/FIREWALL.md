# Firewall WSL (ufw) — reglas de producción t3os

Contexto: WSL2 en modo NAT. El Bitaxe (192.168.18.45) llega vía portproxy de
Windows, por lo que el origen visible es la puerta de enlace NAT (172.21.x.1).
La subred WSL cambia en cada reinicio de Windows → se permite el rango privado
completo 172.16.0.0/12 (cubre cualquier subred futura; excluye LAN e internet).

## Reglas (aplicadas 2026-12-12)
```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 172.16.0.0/12 to any port 3333 proto tcp comment 'Bitaxe via portproxy WSL-NAT'
sudo ufw allow OpenSSH
sudo ufw --force enable
sudo ufw status numbered → solo esas 2 reglas entrantes
tail -2 logs/proxy_events.jsonl → shares frescos accepted:true
Rollback de emergencia: sudo ufw disable
Nota: el firewall de Windows (lado portproxy) es una capa separada, no cubierta aquí.
