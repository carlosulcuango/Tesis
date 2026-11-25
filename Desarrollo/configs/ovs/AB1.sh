#!/bin/sh
# Generado por scripts/generar_configs.py. Idempotente: rehace br0 entero.
set -e
B=br0
for p in $(ovs-vsctl list-ports $B); do ovs-vsctl del-port $B "$p"; done
ovs-vsctl set bridge $B rstp_enable=true other_config:rstp-priority=32768
ovs-vsctl add-port $B eth0 vlan_mode=native-untagged tag=999 trunks=100,99,999
ovs-vsctl add-port $B eth1 vlan_mode=native-untagged tag=999 trunks=100,99,999
ovs-vsctl add-port $B eth2 tag=100 -- set port eth2 other_config:rstp-port-admin-edge=true
ovs-vsctl add-port $B eth3 tag=100 -- set port eth3 other_config:rstp-port-admin-edge=true
