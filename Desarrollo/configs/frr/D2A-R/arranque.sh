#!/bin/sh
# Generado por scripts/generar_configs.py. Lo ejecuta la plantilla
# GNS3 «FRR 10.7.1» antes de /usr/lib/frr/docker-start.
/sbin/sysctl -qw net.ipv4.ip_forward=1
mkdir -p /var/log/frr && chown frr:frr /var/log/frr
/sbin/ip link show eth0.10 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.10 type vlan id 10
/sbin/ip link set eth0.10 up
/sbin/ip link show eth0.20 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.20 type vlan id 20
/sbin/ip link set eth0.20 up
/sbin/ip link show eth0.30 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.30 type vlan id 30
/sbin/ip link set eth0.30 up
/sbin/ip link show eth0.40 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.40 type vlan id 40
/sbin/ip link set eth0.40 up
