#!/bin/sh
# Generado por scripts/generar_configs.py. Idempotente: rehace br0 entero.
set -e
B=br0
for p in $(ovs-vsctl list-ports $B); do ovs-vsctl del-port $B "$p"; done
ovs-vsctl set bridge $B rstp_enable=true other_config:rstp-priority=32768
ovs-vsctl add-bond $B po1 eth0 eth1 lacp=active bond_mode=balance-tcp other_config:lacp-time=fast vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
ovs-vsctl add-port $B eth2 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
ovs-vsctl add-port $B eth3 tag=10 -- set port eth3 other_config:rstp-port-admin-edge=true
ovs-vsctl add-port $B eth4 tag=40 -- set port eth4 other_config:rstp-port-admin-edge=true
