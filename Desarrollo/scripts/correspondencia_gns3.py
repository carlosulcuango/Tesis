"""Columna «GNS3» de la matriz de correspondencia (SPEC §7, hito H2), 30/11/2026.

Uso (desde Desarrollo/, con el campus arrancado por etapas y verificar.py en PASS):
    python3 scripts/correspondencia_gns3.py data/raw/gns3/correspondencia
Guarda la salida en bruto de cada ítem (<ítem>/<nodo>.txt) y un resumen (resumen.json) con:
    1 raíz RSTP (ovs-appctl rstp/show br0 en los 8 switches; OVS tiene una sola instancia, DV-01)
    2 roles de puerto en AA1, AA2, AA3 y AB1
    3 miembros de cada bond 802.3ad (/proc/net/bonding/<bond>)
    4 vecinos OSPF y su estado (show ip ospf neighbor en los 6 routers)
    5 FIB hacia 10.20.100.0/24 desde cada Dx-R (ip route show; show ip route de FRR)
    6 maestro/respaldo VRRP por VLAN (show vrrp)
    7 matriz de ping de H10–H40 a SRV1 y SRV2 (1 ping de calentamiento + 5)
    8 traceroute -n H20 → SRV1
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modelo as m  # noqa: E402
from construir import proyecto  # noqa: E402
from verificar import sh, perdida  # noqa: E402

ACCESOS = ["AA1", "AA2", "AA3", "AB1"]
HOSTS_USUARIO = ["H10", "H20", "H30", "H40"]
SERVIDORES = {"SRV1": "10.20.100.11", "SRV2": "10.20.100.12"}


def guardar(base, item, nodo, txt):
    d = os.path.join(base, item)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, nodo + ".txt"), "w").write(txt + "\n")


def main():
    base = os.path.abspath(sys.argv[1])
    pid = proyecto()
    res = {}

    # 1 y 2: RSTP
    raiz, roles = {}, {}
    for n in m.SWITCHES:
        t = sh(pid, n, "ovs-appctl rstp/show br0")
        guardar(base, "1-2-rstp", n, t)
        rid = re.search(r"Root ID:\s+stp-priority\s+\d+\s+stp-system-id\s+(\S+)", t)
        pri = re.search(r"Root ID:\s+stp-priority\s+(\d+)", t)
        raiz[n] = {"es_raiz": "This bridge is the root" in t, "raiz_mac": rid.group(1) if rid else None,
                   "raiz_prioridad": int(pri.group(1)) if pri else None}
        if n in ACCESOS:
            roles[n] = [{"puerto": p, "rol": r, "estado": e, "coste": int(c)}
                        for p, r, e, c in re.findall(r"^\s+(eth\d+|po\d+)\s+(\w+)\s+(\w+)\s+(\d+)", t, re.M)]
    macs_br = {n: sh(pid, n, "ovs-vsctl get bridge br0 other_config:rstp-address 2>/dev/null; "
                            "cat /sys/class/net/br0/address 2>/dev/null").split() for n in m.SWITCHES}
    res["1_raiz_rstp"] = {"por_switch": raiz, "raices": sorted(n for n, v in raiz.items() if v["es_raiz"])}
    res["2_roles_acceso"] = roles

    # 3: bonds
    bonds = []
    for n, sw in m.SWITCHES.items():
        for b in sorted(sw["bonds"]):
            t = sh(pid, n, "cat /proc/net/bonding/%s" % b)
            guardar(base, "3-bonds", "%s-%s" % (n, b), t)
            act = re.search(r"Active Aggregator Info:\s+Aggregator ID: (\d+)\s+Number of ports: (\d+)", t)
            esclavos = re.findall(r"Slave Interface: (\S+)\nMII Status: (\w+).*?Aggregator ID: (\d+)", t, re.S)
            bonds.append({"switch": n, "bond": b, "agregador_activo": act.group(1) if act else None,
                          "miembros": [s for s, _, _ in esclavos],
                          "miembros_activos": [s for s, mii, ag in esclavos
                                               if mii == "up" and act and ag == act.group(1)],
                          "lacp_rate": (re.search(r"LACP rate: (\w+)", t) or [None, None])[1]})
    res["3_bonds"] = bonds

    # 4: OSPF
    ospf = {}
    for r in sorted(m.LOOPBACK):
        t = sh(pid, r, "vtysh -c 'show ip ospf neighbor'")
        guardar(base, "4-ospf", r, t)
        ospf[r] = [{"vecino": v, "estado": e, "interfaz": i}
                   for v, e, i in re.findall(r"^(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\S+)\s+.*?\s+(eth\d+):", t, re.M)]
    res["4_ospf"] = ospf

    # 5: FIB hacia 10.20.100.0/24
    fib = {}
    for r in sorted(m.DIST_R):
        k = sh(pid, r, "ip route show 10.20.100.0/24")
        f = sh(pid, r, "vtysh -c 'show ip route 10.20.100.0/24'")
        guardar(base, "5-fib", r, "# ip route show 10.20.100.0/24\n%s\n\n# show ip route 10.20.100.0/24\n%s" % (k, f))
        fib[r] = {"nucleo": k.splitlines(), "siguientes_saltos": re.findall(r"via (\S+) dev (\S+)", k),
                  "conectada": "proto kernel" in k or "scope link" in k}
    res["5_fib_10.20.100.0/24"] = fib

    # 6: VRRP
    vrrp = []
    for r in sorted(m.DIST_R):
        t = sh(pid, r, "vtysh -c 'show vrrp'")
        guardar(base, "6-vrrp", r, t)
        for vr in json.loads(sh(pid, r, "vtysh -c 'show vrrp json'")):
            vrrp.append({"router": r, "vrid": vr.get("vrid"), "interfaz": vr.get("interface"),
                         "estado": vr.get("v4", {}).get("status"),
                         "prioridad": vr.get("priority", vr.get("configuredPriority")),
                         "vip": (vr.get("v4", {}).get("addresses") or [None])[0]})
    res["6_vrrp"] = vrrp

    # 7: matriz de ping
    ping = []
    for h in HOSTS_USUARIO:
        for s, ip in SERVIDORES.items():
            sh(pid, h, "ping -c 1 -W 1 %s" % ip)
            t = sh(pid, h, "ping -c 5 -W 1 %s" % ip)
            guardar(base, "7-ping", "%s-%s" % (h, s), t)
            ping.append({"host": h, "servidor": s, "perdida_%": perdida(t)})
    res["7_ping"] = ping

    # 8: traceroute
    t = sh(pid, "H20", "traceroute -n -q 1 -w 1 10.20.100.11")
    guardar(base, "8-traceroute", "H20-SRV1", t)
    res["8_traceroute_H20_SRV1"] = re.findall(r"^\s*\d+\s+(\S+)", t, re.M)

    res["macs_puente"] = macs_br
    json.dump(res, open(os.path.join(base, "resumen.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
