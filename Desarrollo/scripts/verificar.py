"""Verificación del modelo GNS3 (SPEC §6): RF-02, RF-04, RF-05, RF-06 y RF-07 -> PASS/FAIL.

Uso (desde Desarrollo/, con el campus en marcha):
    python3 scripts/verificar.py [directorio_salida]
Escribe verificacion.json en el directorio (si se da) y sale con código 0 solo si todo es PASS.
RF-03 (aislamiento L2 entre VLAN) necesita capturas y no se comprueba aquí.
"""
import json
import os
import re
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
from construir import proyecto, contenedor  # noqa: E402

SERVIDORES = ["10.20.100.%d" % h for n, (v, h) in sorted(m.HOSTS.items()) if v == 100]


def sh(pid, n, cmd):
    r = subprocess.run(["docker", "exec", contenedor(pid, n), "sh", "-c", cmd], capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def perdida(txt):
    mt = re.search(r"(\d+) packets transmitted, (\d+) (?:packets )?received", txt)
    return None if not mt else 100.0 * (int(mt.group(1)) - int(mt.group(2))) / int(mt.group(1))


def rf02(pid):
    """Cada host alcanza su puerta de enlace .1 y los dos servidores, con pérdida 0 % (tras un ping de calentamiento)."""
    filas, ok = [], True
    for h, (v, i) in sorted(m.HOSTS.items()):
        red, _ = m.SUBRED[v]
        mi_ip = "%s.%d" % (red, i)
        for dst in ["%s.%d" % (red, m.VRRP_VIP_HOST)] + [s for s in SERVIDORES if s != mi_ip]:
            sh(pid, h, "ping -c 1 -W 1 %s" % dst)                      # calentamiento (ARP)
            out = sh(pid, h, "ping -c 5 -W 1 %s" % dst)
            p = perdida(out)
            filas.append({"host": h, "destino": dst, "perdida_%": p})
            ok &= (p == 0.0)
    return ok, filas


def rf07(pid):
    """D1x Master y D2x Backup en todas las VLAN; los hosts aprenden la .1 con la MAC virtual.
    Se ejecuta después de RF-02, que obliga a cada host a resolver la .1 por ARP."""
    ok, filas = True, []
    for r, (bloque, host) in sorted(m.DIST_R.items()):
        txt = sh(pid, r, "vtysh -c 'show vrrp json'")
        try:
            datos = json.loads(txt)
        except ValueError:
            return False, [{"router": r, "error": txt[:200]}]
        esperado = "Master" if m.VRRP_PRIORIDAD[host] == 110 else "Backup"
        for vr in datos:
            est = vr.get("v4", {}).get("status")
            fila = {"router": r, "vrid": vr.get("vrid"), "interfaz": vr.get("interface"), "estado_v4": est,
                    "prioridad": vr.get("configuredPriority", vr.get("priority")),
                    "anuncio_ms": vr.get("advertisementInterval"), "preempt": vr.get("preemptMode"),
                    "esperado": esperado}
            filas.append(fila)
            ok &= (est == esperado)
        vlans = m.VLAN_A if bloque == "A" else m.VLAN_B
        ok &= (len(datos) == len(vlans))
    arp = []
    for h, (v, i) in sorted(m.HOSTS.items()):
        red, _ = m.SUBRED[v]
        vip = "%s.%d" % (red, m.VRRP_VIP_HOST)
        linea = sh(pid, h, "ip neigh show %s dev eth0" % vip)
        mac = re.search(r"lladdr (\S+)", linea)
        esperado = "00:00:5e:00:01:%02x" % v
        arp.append({"host": h, "vip": vip, "mac": mac.group(1) if mac else None, "esperada": esperado})
        ok &= bool(mac) and mac.group(1) == esperado
    return ok, {"vrrp": filas, "arp_vip_en_hosts": arp}


def rf04(pid):
    """D1x-SW raíz de su bloque; cada switch no raíz tiene exactamente un puerto Root."""
    ok, filas = True, {}
    for n in m.SWITCHES:
        txt = sh(pid, n, "ovs-appctl rstp/show br0")
        raiz = "This bridge is the root" in txt
        roles = re.findall(r"^\s+(eth\d+|po\d+)\s+(\w+)\s+(\w+)\s+(\d+)", txt, re.M)
        nroot = sum(1 for p in roles if p[1] == "Root")
        debe_raiz = n in ("D1A-SW", "D1B-SW")
        filas[n] = {"raiz": raiz, "puertos": roles}
        ok &= (raiz == debe_raiz) and (raiz or nroot == 1)
    return ok, filas


def rf05(pid):
    """Cada bond 802.3ad con todos sus miembros en el agregador activo y un socio LACP."""
    ok, filas = True, []
    for n, sw in m.SWITCHES.items():
        for b, miembros in sorted(sw["bonds"].items()):
            t = sh(pid, n, "cat /proc/net/bonding/%s" % b)
            act = re.search(r"Active Aggregator Info:\s+Aggregator ID: (\d+)\s+Number of ports: (\d+).*?Partner Mac Address: (\S+)", t, re.S)
            mii = re.findall(r"Slave Interface: (\S+)\nMII Status: (\w+)", t)
            bien = ("802.3ad" in t and act and int(act.group(2)) == len(miembros)
                    and act.group(3) != "00:00:00:00:00:00" and all(s == "up" for _, s in mii))
            filas.append({"switch": n, "bond": b, "agregador_activo": act.group(1) if act else None,
                          "puertos_activos": int(act.group(2)) if act else 0, "miembros": len(miembros),
                          "socio": act.group(3) if act else None, "mii": mii})
            ok &= bool(bien)
    return ok, filas


def rf06(pid):
    """18 adyacencias OSPF Full, todas point-to-point («Full/-», sin DR/BDR, EL-02 del 27/11/2026), y ECMP
    (2 caminos) desde cada Dx-R hacia la red del otro bloque."""
    vec = {r: sh(pid, r, "vtysh -c 'show ip ospf neighbor'") for r in m.LOOPBACK}
    full = sum(t.count("Full") for t in vec.values())
    full_p2p = sum(len(re.findall(r"\sFull/-\s", t)) for t in vec.values())
    con_dr = sum(len(re.findall(r"/(DR|Backup|DROther)\s", t)) for t in vec.values())
    tipos = {}
    for r in m.LOOPBACK:
        js = json.loads(sh(pid, r, "vtysh -c 'show ip ospf interface json'") or "{}")
        for i, d in js.get("interfaces", {}).items():
            if i.startswith("eth") and "." not in i:
                tipos["%s %s" % (r, i)] = d.get("networkType")
    no_p2p = sorted(k for k, v in tipos.items() if v != "POINTOPOINT")
    ecmp = {}
    for r, (bloque, _) in sorted(m.DIST_R.items()):
        destino = "10.20.100.0/24" if bloque == "A" else "10.10.10.0/24"
        txt = sh(pid, r, "vtysh -c 'show ip route %s'" % destino)
        ecmp[r] = {"destino": destino, "caminos": len(re.findall(r"^\s+\* \S+, via", txt, re.M))}
    ok = (full == 18 and full_p2p == 18 and con_dr == 0 and len(tipos) == 18 and not no_p2p
          and all(v["caminos"] == 2 for v in ecmp.values()))
    return ok, {"ospf_full": full, "ospf_full_p2p": full_p2p, "vecinos_con_dr_bdr": con_dr,
                "interfaces_p2p": len(tipos) - len(no_p2p), "interfaces_no_p2p": no_p2p, "ecmp": ecmp}


def main(salida=None):
    pid = proyecto()
    res = {"inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    for nombre, f in (("RF-04", rf04), ("RF-05", rf05), ("RF-06", rf06), ("RF-02", rf02), ("RF-07", rf07)):
        ok, det = f(pid)
        res[nombre] = {"resultado": "PASS" if ok else "FAIL", "detalle": det}
        print("%s %s" % (nombre, "PASS" if ok else "FAIL"), flush=True)
    res["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    if salida:
        os.makedirs(salida, exist_ok=True)
        with open(os.path.join(salida, "verificacion.json"), "w") as fh:
            json.dump(res, fh, indent=1, ensure_ascii=False)
    return all(v["resultado"] == "PASS" for k, v in res.items() if k.startswith("RF-"))


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else None) else 1)
