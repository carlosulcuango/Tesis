#!/bin/sh
# Generado por scripts/generar_configs.py. Idempotente: rehace br0 entero.
set -e
B=br0
for p in $(ovs-vsctl list-ports $B); do ovs-vsctl del-port $B "$p"; done
ovs-vsctl set bridge $B rstp_enable=true other_config:rstp-priority=4096
ovs-vsctl add-bond $B po1 eth1 eth2 lacp=active bond_mode=balance-tcp other_config:lacp-time=fast vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
ovs-vsctl add-bond $B po2 eth3 eth4 lacp=active bond_mode=balance-tcp other_config:lacp-time=fast vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
ovs-vsctl add-port $B eth0 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
ovs-vsctl add-port $B eth5 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
ovs-vsctl add-port $B eth6 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999
