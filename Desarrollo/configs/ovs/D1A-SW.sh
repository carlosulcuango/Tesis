#!/bin/sh
# Generado por scripts/generar_configs.py (D-15). Idempotente: rehace br0 entero.
# Requiere la imagen campus-ovs (iproute2 + /usr/local/sbin/campus-bonds.sh).
set -e
B=br0
cat > /etc/openvswitch/bonds.conf <<'EOF'
# Generado por scripts/generar_configs.py. Lo lee campus-bonds.sh al arrancar el contenedor.
po1 eth1 eth2
po2 eth3 eth4
EOF
/usr/local/sbin/campus-bonds.sh
for p in $(ovs-vsctl list-ports $B); do ovs-vsctl del-port $B "$p"; done
ovs-vsctl set bridge $B rstp_enable=true other_config:rstp-priority=4096
ovs-vsctl add-port $B po1 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999 -- set port po1 other_config:rstp-path-cost=3 other_config:rstp-port-auto-edge=false
ovs-vsctl add-port $B po2 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999 -- set port po2 other_config:rstp-path-cost=3 other_config:rstp-port-auto-edge=false
ovs-vsctl add-port $B eth0 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999 -- set port eth0 other_config:rstp-path-cost=4 other_config:rstp-port-admin-edge=true
ovs-vsctl add-port $B eth5 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999 -- set port eth5 other_config:rstp-path-cost=4 other_config:rstp-port-auto-edge=false
ovs-vsctl add-port $B eth6 vlan_mode=native-untagged tag=999 trunks=10,20,30,40,99,999 -- set port eth6 other_config:rstp-path-cost=4 other_config:rstp-port-auto-edge=false
