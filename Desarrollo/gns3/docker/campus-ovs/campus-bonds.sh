#!/bin/sh
# Crea los bonds 802.3ad del núcleo listados en /etc/openvswitch/bonds.conf antes de arrancar OVS.
# Formato, una línea por bond:  <nombre> <miembro> <miembro> ...   (las líneas con # se ignoran)
# Opciones fijas (SPEC §4.4, D-15): LACP activo, lacp_rate fast, hash de capa 3+4, miimon 100 ms.
CONF=/etc/openvswitch/bonds.conf
LOG=/var/log/campus-bonds.log
[ -f "$CONF" ] || exit 0
while read -r nombre miembros; do
  case "$nombre" in ''|\#*) continue ;; esac
  ip link show "$nombre" >/dev/null 2>&1 || \
    ip link add "$nombre" type bond mode 802.3ad miimon 100 lacp_rate fast xmit_hash_policy layer3+4
  for m in $miembros; do
    # ya es miembro de este bond: no tocarlo (evita un parpadeo al reaplicar la configuración)
    [ "$(basename "$(readlink /sys/class/net/$m/master 2>/dev/null)")" = "$nombre" ] && continue
    ip link set "$m" down
    ip link set "$m" master "$nombre"
    ip link set "$m" up
  done
  ip link set "$nombre" up
  echo "$(date -Iseconds) $nombre <- $miembros" >> "$LOG"
done < "$CONF"
exit 0
