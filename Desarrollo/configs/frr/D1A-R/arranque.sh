#!/bin/sh
# Generado por scripts/generar_configs.py. Lo ejecuta la plantilla
# GNS3 «FRR 10.7.1» antes de /usr/lib/frr/docker-start.
/sbin/sysctl -qw net.ipv4.ip_forward=1
mkdir -p /var/log/frr && chown frr:frr /var/log/frr
# GNS3 reutiliza el contenedor en stop+start: los .pid de la ejecución anterior siguen en /var/run/frr y
# daemon_stop (frrcommon.sh) mata el PID que contengan si existe. Con PID reutilizados eso tumbó C1 (25/11/2026).
rm -f /var/run/frr/*.pid
/sbin/ip link show eth0.10 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.10 type vlan id 10
/sbin/ip link set eth0.10 up
/sbin/ip link show eth0.20 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.20 type vlan id 20
/sbin/ip link set eth0.20 up
/sbin/ip link show eth0.30 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.30 type vlan id 30
/sbin/ip link set eth0.30 up
/sbin/ip link show eth0.40 >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.40 type vlan id 40
/sbin/ip link set eth0.40 up
/sbin/sysctl -qw net.ipv4.conf.all.arp_ignore=1 net.ipv4.conf.default.arp_ignore=1
/sbin/sysctl -qw net.ipv4.conf.all.ignore_routes_with_linkdown=1 net.ipv4.conf.default.ignore_routes_with_linkdown=1
/sbin/ip link show vrrp4-10 >/dev/null 2>&1 || /sbin/ip link add vrrp4-10 link eth0.10 type macvlan mode bridge
/sbin/ip link set dev vrrp4-10 address 00:00:5e:00:01:0a
/sbin/ip link set dev vrrp4-10 addrgenmode random
/sbin/ip addr replace 10.10.10.1/24 dev vrrp4-10
/sbin/ip link set dev vrrp4-10 up
/sbin/ip link show vrrp4-20 >/dev/null 2>&1 || /sbin/ip link add vrrp4-20 link eth0.20 type macvlan mode bridge
/sbin/ip link set dev vrrp4-20 address 00:00:5e:00:01:14
/sbin/ip link set dev vrrp4-20 addrgenmode random
/sbin/ip addr replace 10.10.20.1/24 dev vrrp4-20
/sbin/ip link set dev vrrp4-20 up
/sbin/ip link show vrrp4-30 >/dev/null 2>&1 || /sbin/ip link add vrrp4-30 link eth0.30 type macvlan mode bridge
/sbin/ip link set dev vrrp4-30 address 00:00:5e:00:01:1e
/sbin/ip link set dev vrrp4-30 addrgenmode random
/sbin/ip addr replace 10.10.30.1/23 dev vrrp4-30
/sbin/ip link set dev vrrp4-30 up
/sbin/ip link show vrrp4-40 >/dev/null 2>&1 || /sbin/ip link add vrrp4-40 link eth0.40 type macvlan mode bridge
/sbin/ip link set dev vrrp4-40 address 00:00:5e:00:01:28
/sbin/ip link set dev vrrp4-40 addrgenmode random
/sbin/ip addr replace 10.10.40.1/24 dev vrrp4-40
/sbin/ip link set dev vrrp4-40 up
