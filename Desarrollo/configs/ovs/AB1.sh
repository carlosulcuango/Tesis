#!/bin/sh
# Generado por scripts/generar_configs.py (D-15). Idempotente: rehace br0 entero.
# Requiere la imagen campus-ovs (iproute2 + /usr/local/sbin/campus-bonds.sh).
set -e
B=br0
cat > /etc/openvswitch/bonds.conf <<'EOF'
# Generado por scripts/generar_configs.py. Lo lee campus-bonds.sh al arrancar el contenedor.
EOF
/usr/local/sbin/campus-bonds.sh
for p in $(ovs-vsctl list-ports $B); do ovs-vsctl del-port $B "$p"; done
ovs-vsctl set bridge $B rstp_enable=true other_config:rstp-priority=32768
ovs-vsctl add-port $B eth0 vlan_mode=native-untagged tag=999 trunks=100,99,999 -- set port eth0 other_config:rstp-path-cost=4 other_config:rstp-port-auto-edge=false
ovs-vsctl add-port $B eth1 vlan_mode=native-untagged tag=999 trunks=100,99,999 -- set port eth1 other_config:rstp-path-cost=4 other_config:rstp-port-auto-edge=false
ovs-vsctl add-port $B eth2 tag=100 -- set port eth2 other_config:rstp-port-admin-edge=true
ovs-vsctl add-port $B eth3 tag=100 -- set port eth3 other_config:rstp-port-admin-edge=true
