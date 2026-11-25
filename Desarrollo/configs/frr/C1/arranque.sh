#!/bin/sh
# Generado por scripts/generar_configs.py. Lo ejecuta la plantilla
# GNS3 «FRR 10.7.1» antes de /usr/lib/frr/docker-start.
/sbin/sysctl -qw net.ipv4.ip_forward=1
mkdir -p /var/log/frr && chown frr:frr /var/log/frr
