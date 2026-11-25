#!/bin/sh
# Generado por scripts/generar_configs.py. Lo ejecuta la plantilla
# GNS3 «FRR 10.7.1» antes de /usr/lib/frr/docker-start.
/sbin/sysctl -qw net.ipv4.ip_forward=1
mkdir -p /var/log/frr && chown frr:frr /var/log/frr
# GNS3 reutiliza el contenedor en stop+start: los .pid de la ejecución anterior siguen en /var/run/frr y
# daemon_stop (frrcommon.sh) mata el PID que contengan si existe. Con PID reutilizados eso tumbó C1 (25/11/2026).
rm -f /var/run/frr/*.pid
/sbin/ip link show eth0.100 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.100 type vlan id 100
/sbin/ip link set eth0.100 up
/sbin/sysctl -qw net.ipv4.conf.all.arp_ignore=1 net.ipv4.conf.default.arp_ignore=1
/sbin/sysctl -qw net.ipv4.conf.all.ignore_routes_with_linkdown=1 net.ipv4.conf.default.ignore_routes_with_linkdown=1
/sbin/ip link show vrrp4-100 >/dev/null 2>&1 || /sbin/ip link add vrrp4-100 link eth0.100 type macvlan mode bridge
/sbin/ip link set dev vrrp4-100 address 00:00:5e:00:01:64
/sbin/ip link set dev vrrp4-100 addrgenmode random
/sbin/ip addr replace 10.20.100.1/24 dev vrrp4-100
/sbin/ip link set dev vrrp4-100 up
