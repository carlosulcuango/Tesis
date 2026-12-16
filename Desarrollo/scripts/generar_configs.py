"""Genera configs/{frr,ovs,hosts} a partir de modelo.py (SPEC §12.1, RF-08).

Uso:  python3 scripts/generar_configs.py      (desde Desarrollo/)
Perfil de temporizadores: P0 «por defecto» (§4.4): no se escribe ningún
temporizador OSPF, valen los del protocolo (hello 10 s / dead 40 s).
FHRP (VRRP) NO se configura: pendiente de decisión (divergencias-pendientes.md).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modelo as m  # noqa: E402

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "configs")

DAEMONS = """# Generado por scripts/generar_configs.py. ospfd (y vrrpd en la distribución, D-03).
bgpd=no
ospfd=yes
ospf6d=no
ripd=no
ripngd=no
isisd=no
pimd=no
pim6d=no
ldpd=no
nhrpd=no
eigrpd=no
babeld=no
sharpd=no
pbrd=no
bfdd=no
fabricd=no
vrrpd=%(vrrpd)s
pathd=no
vtysh_enable=yes
zebra_options="  -A 127.0.0.1 -s 90000000"
mgmtd_options="  -A 127.0.0.1"
ospfd_options="  -A 127.0.0.1"
staticd_options="-A 127.0.0.1"
"""


def escribir(ruta, texto):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w") as f:
        f.write(texto)


def frr(nodo, p2p):
    ifs = sorted(a for (n, a) in p2p if n == nodo)
    lineas = ["! Generado por scripts/generar_configs.py — perfil P0",
              "frr version 10.7.1", "frr defaults traditional", "hostname " + nodo,
              "log file /var/log/frr/frr.log informational", "log timestamp precision 3",
              "service integrated-vtysh-config", "!",
              "interface lo", " ip address %s/32" % m.LOOPBACK[nodo], " ip ospf area 0", " ip ospf passive",
              "exit", "!"]
    for a in ifs:
        # EL-02 (decisión del usuario, 27/11/2026): tipo de red point-to-point en los 9 enlaces /30, como en el
        # modelo PT (allí, en broadcast, OSPF se queda en WAITING y no converge). Sin elección de DR/BDR.
        lineas += ["interface eth%d" % a, " ip address " + p2p[(nodo, a)], " ip ospf area 0",
                   " ip ospf network point-to-point", " ip ospf cost 1", "exit", "!"]
    if nodo in m.DIST_R:
        bloque, host = m.DIST_R[nodo]
        for v in (m.VLAN_A if bloque == "A" else m.VLAN_B):
            red, pref = m.SUBRED[v]
            lineas += ["interface eth0.%d" % v, " ip address %s.%d/%d" % (red, host, pref),
                       " ip ospf area 0", " ip ospf passive", " ip ospf cost 10",
                       " vrrp %d version 3" % v,
                       " vrrp %d priority %d" % (v, m.VRRP_PRIORIDAD[host]),
                       " vrrp %d advertisement-interval %d" % (v, m.VRRP_ANUNCIO_MS),
                       " vrrp %d preempt" % v,
                       " vrrp %d ip %s.%d" % (v, red, m.VRRP_VIP_HOST),
                       "exit", "!"]
    # Mismo ancho de banda de referencia que en Packet Tracer (auto-cost reference-bandwidth 1000, en Mbit/s).
    # FRRouting no conoce la velocidad de las interfaces veth de los contenedores (las toma como 10 Mbit/s: coste 10
    # en los datos de V-04), así que el coste se fija explícito con el valor que calcula Packet Tracer con esa
    # referencia: 1 en los enlaces punto a punto (Gigabit) y 10 en las interfaces de VLAN (15/12/2026).
    lineas += ["router ospf", " ospf router-id " + m.LOOPBACK[nodo], " auto-cost reference-bandwidth 1000",
               "exit", "!", "end", ""]
    return "\n".join(lineas)


def arranque(nodo):
    vlans = []
    if nodo in m.DIST_R:
        vlans = m.VLAN_A if m.DIST_R[nodo][0] == "A" else m.VLAN_B
    s = ["#!/bin/sh", "# Generado por scripts/generar_configs.py. Lo ejecuta la plantilla",
         "# GNS3 «FRR 10.7.1» antes de /usr/lib/frr/docker-start.",
         "/sbin/sysctl -qw net.ipv4.ip_forward=1",
         "mkdir -p /var/log/frr && chown frr:frr /var/log/frr",
         "# GNS3 reutiliza el contenedor en stop+start: los .pid de la ejecución anterior siguen en /var/run/frr y",
         "# daemon_stop (frrcommon.sh) mata el PID que contengan si existe. Con PID reutilizados eso tumbó C1 (25/11/2026).",
         "rm -f /var/run/frr/*.pid"]
    for v in vlans:
        s += ["/sbin/ip link show eth0.%d >/dev/null 2>&1 || /sbin/ip link add link eth0 name eth0.%d type vlan id %d" % (v, v, v),
              "/sbin/ip link set eth0.%d up" % v]
    if vlans:
        # D-03: macvlan de VRRP por VLAN (FRR no las crea). Modo bridge y addrgenmode random, como pide la
        # documentación de vrrpd; addrgenmode se fija tras crearla porque en la creación el núcleo lo rechaza
        # («Address family not supported»). arp_ignore=1: el Backup no responde ARP de la IP virtual por eth0.<vlan>.
        s += ["/sbin/sysctl -qw net.ipv4.conf.all.arp_ignore=1 net.ipv4.conf.default.arp_ignore=1"]
        # En el Backup la macvlan está en protodown y su ruta conectada queda «linkdown», pero el núcleo la sigue
        # eligiendo: el tráfico que el núcleo (ECMP) envía por el Backup se perdía (RF-02, 25/11/2026).
        s += ["/sbin/sysctl -qw net.ipv4.conf.all.ignore_routes_with_linkdown=1 net.ipv4.conf.default.ignore_routes_with_linkdown=1"]
        for v in vlans:
            red, pref = m.SUBRED[v]
            mv = "vrrp4-%d" % v
            s += ["/sbin/ip link show %s >/dev/null 2>&1 || /sbin/ip link add %s link eth0.%d type macvlan mode bridge" % (mv, mv, v),
                  "/sbin/ip link set dev %s address 00:00:5e:00:01:%02x" % (mv, v),
                  "/sbin/ip link set dev %s addrgenmode random" % mv,
                  "/sbin/ip addr replace %s.%d/%d dev %s" % (red, m.VRRP_VIP_HOST, pref, mv),
                  "/sbin/ip link set dev %s up" % mv]
    return "\n".join(s) + "\n"


def ovs(nodo):
    """D-15: bonds 802.3ad del núcleo (persisten en /etc/openvswitch/bonds.conf) + br0 con RSTP."""
    sw = m.SWITCHES[nodo]
    trunks = ",".join(str(v) for v in m.TRONCAL[sw["bloque"]])
    troncal = "vlan_mode=native-untagged tag=%d trunks=%s" % (m.VLAN_NATIVA, trunks)
    s = ["#!/bin/sh", "# Generado por scripts/generar_configs.py (D-15). Idempotente: rehace br0 entero.",
         "# Requiere la imagen campus-ovs (iproute2 + /usr/local/sbin/campus-bonds.sh).",
         "set -e", "B=br0",
         "cat > /etc/openvswitch/bonds.conf <<'EOF'",
         "# Generado por scripts/generar_configs.py. Lo lee campus-bonds.sh al arrancar el contenedor."]
    s += ["%s %s" % (n, " ".join("eth%d" % i for i in mi)) for n, mi in sorted(sw["bonds"].items())]
    s += ["EOF",
          "/usr/local/sbin/campus-bonds.sh",
          "for p in $(ovs-vsctl list-ports $B); do ovs-vsctl del-port $B \"$p\"; done",
          "ovs-vsctl set bridge $B rstp_enable=true other_config:rstp-priority=%d"
          % m.RSTP_PRIORIDAD.get(nodo, 32768)]
    hacia_router = {ib for a, ia, b, ib in m.L2 if b == nodo and a in m.DIST_R}
    auto = "true" if m.RSTP_AUTO_EDGE_ENTRE_SWITCHES else "false"
    for nombre in sorted(sw["bonds"]):
        s.append("ovs-vsctl add-port $B %s %s -- set port %s other_config:rstp-path-cost=%d other_config:rstp-port-auto-edge=%s"
                 % (nombre, troncal, nombre, m.COSTE_RSTP["bond"], auto))
    for i in sw["troncales"]:
        if i in hacia_router:   # troncal interno hacia el router FRR: borde administrativo
            s.append("ovs-vsctl add-port $B eth%d %s -- set port eth%d other_config:rstp-path-cost=%d other_config:rstp-port-admin-edge=true"
                     % (i, troncal, i, m.COSTE_RSTP["troncal"]))
        else:
            s.append("ovs-vsctl add-port $B eth%d %s -- set port eth%d other_config:rstp-path-cost=%d other_config:rstp-port-auto-edge=%s"
                     % (i, troncal, i, m.COSTE_RSTP["troncal"], auto))
    for i, v in sorted(sw["acceso"].items()):
        s.append("ovs-vsctl add-port $B eth%d tag=%d -- set port eth%d other_config:rstp-port-admin-edge=true"
                 % (i, v, i))
    return "\n".join(s) + "\n"


def host(nodo):
    v, h = m.HOSTS[nodo]
    red, pref = m.SUBRED[v]
    return ("# Generado por scripts/generar_configs.py\n"
            "auto eth0\niface eth0 inet static\n\taddress %s.%d\n\tnetmask %s\n\tgateway %s.1\n"
            % (red, h, prefijo_a_mascara(pref), red))


def prefijo_a_mascara(p):
    n = (0xFFFFFFFF << (32 - p)) & 0xFFFFFFFF
    return ".".join(str((n >> s) & 255) for s in (24, 16, 8, 0))


def main():
    p2p = m.p2p_direcciones()
    for nodo in m.LOOPBACK:
        d = os.path.join(RAIZ, "frr", nodo)
        escribir(os.path.join(d, "frr.conf"), frr(nodo, p2p))
        escribir(os.path.join(d, "daemons"), DAEMONS % {"vrrpd": "yes" if nodo in m.DIST_R else "no"})
        escribir(os.path.join(d, "vtysh.conf"), "service integrated-vtysh-config\n")
        escribir(os.path.join(d, "arranque.sh"), arranque(nodo))
    for nodo in m.SWITCHES:
        escribir(os.path.join(RAIZ, "ovs", nodo + ".sh"), ovs(nodo))
    for nodo in m.HOSTS:
        escribir(os.path.join(RAIZ, "hosts", nodo + ".interfaces"), host(nodo))
    print("configs generadas en", os.path.normpath(RAIZ))


if __name__ == "__main__":
    main()
