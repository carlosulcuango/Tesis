#!/bin/sh
# Generado por scripts/generar_configs.py. Lo ejecuta la plantilla
# GNS3 «FRR 10.7.1» antes de /usr/lib/frr/docker-start.
/sbin/sysctl -qw net.ipv4.ip_forward=1
mkdir -p /var/log/frr && chown frr:frr /var/log/frr
# GNS3 reutiliza el contenedor en stop+start: los .pid de la ejecución anterior siguen en /var/run/frr y
# daemon_stop (frrcommon.sh) mata el PID que contengan si existe. Con PID reutilizados eso tumbó C1 (25/11/2026).
rm -f /var/run/frr/*.pid
