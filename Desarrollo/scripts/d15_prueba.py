"""D-15: ¿qué implementación L2 combina LACP y RSTP sin bucles? Banco de dos switches.

Proyecto GNS3 aparte («D-15-prueba»), nunca el campus. Topología:
    H1 —eth4 SW1 eth1,eth2 ═══ eth1,eth2 SW2 eth4— H2      (bond LACP de 2 miembros)
              SW1 eth3 ──────────────── eth3 SW2           (enlace paralelo: cierra el bucle)
SW1 = raíz RSTP (prioridad 4096), SW2 = 8192. El primer arranque se hace con eth2 y eth3
suspendidos (un solo camino) para que el init.sh de la imagen OVS no forme bucles.

Uso (desde Desarrollo/):
  python3 scripts/d15_prueba.py crear              # proyecto, nodos, enlaces y arranque seguro
  python3 scripts/d15_prueba.py t0  <salida>       # (referencia) bond nativo de OVS + RSTP, bucle SUSPENDIDO
  python3 scripts/d15_prueba.py t1  <salida>       # (a) bond 802.3ad del núcleo como puerto OVS + RSTP, bucle ACTIVO
  python3 scripts/d15_prueba.py detener
Vigilante: si un puerto supera UMBRAL tramas/s, se suspende el enlace del bucle y se aborta.
"""
import json
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from gns3api import GNS3  # noqa: E402

PROYECTO = "D-15-prueba"
T_OVS, T_HOST = "Open vSwitch 2.17.12", "campus-host 1.0"
HELPER = "campus-host:1.0"   # tiene iproute2 7.0 con soporte de bond (la imagen OVS solo trae busybox ip)
NODOS = {"SW1": (T_OVS, -150, 0), "SW2": (T_OVS, 150, 0), "H1": (T_HOST, -300, 150), "H2": (T_HOST, 300, 150)}
ENLACES = {"m1": ("SW1", 1, "SW2", 1), "m2": ("SW1", 2, "SW2", 2), "bucle": ("SW1", 3, "SW2", 3),
           "h1": ("SW1", 4, "H1", 0), "h2": ("SW2", 4, "H2", 0)}
PRIO = {"SW1": 4096, "SW2": 8192}
IP = {"H1": "192.168.15.1/24", "H2": "192.168.15.2/24"}
UMBRAL = 2000  # tramas/s por puerto
g = GNS3()


def pid():
    for p in g.get("/projects"):
        if p["name"] == PROYECTO:
            if p["status"] != "opened":
                g.post("/projects/%s/open" % p["project_id"])
            return p["project_id"]
    return None


def nodos(p):
    return {n["name"]: n for n in g.get("/projects/%s/nodes" % p)}


def enlace_id(p, clave):
    a, ia, b, ib = ENLACES[clave]
    ns = nodos(p)
    obj = {(ns[a]["node_id"], ia), (ns[b]["node_id"], ib)}
    for l in g.get("/projects/%s/links" % p):
        if {(e["node_id"], e["adapter_number"]) for e in l["nodes"]} == obj:
            return l["link_id"]
    raise KeyError(clave)


def suspender(p, clave, si):
    g.put("/projects/%s/links/%s" % (p, enlace_id(p, clave)), {"suspend": si})


def cont(p, n):
    return "GNS3.%s.%s" % (n, p)


def sh(c, cmd, ok=True):
    r = subprocess.run(["docker", "exec", c, "sh", "-c", cmd], capture_output=True, text=True)
    if ok and r.returncode:
        raise RuntimeError("%s: %s\n%s" % (c, cmd, r.stderr))
    return (r.stdout + r.stderr).strip()


def helper(p, n, cmd):
    """iproute2 de campus-host dentro del espacio de red del contenedor OVS."""
    r = subprocess.run(["docker", "run", "--rm", "--privileged", "--network", "container:" + cont(p, n),
                        HELPER, "sh", "-c", cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("helper %s: %s\n%s" % (n, cmd, r.stderr))
    return (r.stdout + r.stderr).strip()


def rx(p):
    out = {}
    for n in ("SW1", "SW2"):
        for line in sh(cont(p, n), "for i in /sys/class/net/eth*; do echo $(basename $i) $(cat $i/statistics/rx_packets); done").splitlines():
            k, v = line.split()
            out["%s.%s" % (n, k)] = int(v)
    return out


def vigilar(p, seg, log):
    """Muestrea rx por puerto; si hay tormenta, suspende el bucle y aborta."""
    a = rx(p)
    t = time.time()
    time.sleep(seg)
    b = rx(p)
    dt = time.time() - t
    tasa = {k: round((b[k] - a[k]) / dt, 1) for k in a}
    peor = max(tasa.values())
    log["muestras"].append({"t": time.strftime("%H:%M:%S"), "seg": round(dt, 2), "tramas_s": tasa,
                            "loadavg": open("/proc/loadavg").read().split()[:3]})
    if peor > UMBRAL:
        suspender(p, "bucle", True)
        log["tormenta"] = True
        raise SystemExit("TORMENTA: %s tramas/s; bucle suspendido" % peor)
    return tasa


def crear():
    p = pid() or g.post("/projects", {"name": PROYECTO, "auto_close": False})["project_id"]
    tpl = {t["name"]: t["template_id"] for t in g.get("/templates")}
    ns = nodos(p)
    for n, (t, x, y) in NODOS.items():
        if n not in ns:
            nn = g.post("/projects/%s/templates/%s" % (p, tpl[t]), {"x": x, "y": y, "compute_id": "local"})
            g.put("/projects/%s/nodes/%s" % (p, nn["node_id"]), {"name": n})
    ns = nodos(p)
    hechos = {frozenset((e["node_id"], e["adapter_number"]) for e in l["nodes"]) for l in g.get("/projects/%s/links" % p)}
    for a, ia, b, ib in ENLACES.values():
        if frozenset({(ns[a]["node_id"], ia), (ns[b]["node_id"], ib)}) not in hechos:
            g.post("/projects/%s/links" % p, {"nodes": [{"node_id": ns[a]["node_id"], "adapter_number": ia, "port_number": 0},
                                                       {"node_id": ns[b]["node_id"], "adapter_number": ib, "port_number": 0}]})
    assert {n["node_type"] for n in nodos(p).values()} == {"docker"}
    suspender(p, "m2", True)
    suspender(p, "bucle", True)          # un solo camino SW1–SW2 durante el primer arranque
    g.post("/projects/%s/nodes/start" % p, timeout=300)
    for h, ip in IP.items():
        sh(cont(p, h), "ip addr replace %s dev eth0 && ip link set eth0 up" % ip)
    print("proyecto", p, "| nodos:", sorted(nodos(p)), "| m2 y bucle suspendidos")


def base_ovs(p, n):
    c = cont(p, n)
    for port in sh(c, "ovs-vsctl list-ports br0").split():
        sh(c, "ovs-vsctl del-port br0 %s" % port)
    sh(c, "ovs-vsctl set bridge br0 rstp_enable=true other_config:rstp-priority=%d" % PRIO[n])
    # quitar un bond del núcleo de una prueba anterior
    helper(p, n, "ip link show bond0 >/dev/null 2>&1 && ip link del bond0 || true")


def estado(p):
    out = {}
    for n in ("SW1", "SW2"):
        c = cont(p, n)
        out[n] = {"rstp": sh(c, "ovs-appctl rstp/show br0", ok=False),
                  "bond": sh(c, "ovs-appctl bond/show", ok=False),
                  "lacp": sh(c, "ovs-appctl lacp/show", ok=False),
                  "puertos": sh(c, "ovs-vsctl list-ports br0", ok=False),
                  "kernel_bond": sh(c, "cat /proc/net/bonding/bond0 2>/dev/null || echo '(sin bond0 del núcleo)'", ok=False)}
    return out


def guardar(salida, nombre, obj):
    os.makedirs(salida, exist_ok=True)
    with open(os.path.join(salida, nombre), "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    print("evidencia:", os.path.join(salida, nombre))


def ping(p, origen, destino, extra=""):
    return sh(cont(p, origen), "ping -c 5 -W 1 %s %s" % (extra, destino), ok=False)


def t0(salida):
    """Referencia: bond nativo de OVS. Bucle SUSPENDIDO todo el tiempo (no se busca la tormenta)."""
    p = pid()
    suspender(p, "bucle", True)
    for n in ("SW1", "SW2"):
        base_ovs(p, n)
        c = cont(p, n)
        sh(c, "ovs-vsctl add-bond br0 po1 eth1 eth2 lacp=active bond_mode=balance-tcp other_config:lacp-time=fast")
        sh(c, "ovs-vsctl add-port br0 eth3 && ovs-vsctl add-port br0 eth4 -- set port eth4 other_config:rstp-port-admin-edge=true")
    suspender(p, "m2", False)
    time.sleep(8)
    log = {"prueba": "t0", "inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "bucle": "suspendido",
           "estado": estado(p), "ping_H1_H2": ping(p, "H1", "192.168.15.2")}
    guardar(salida, "t0-ovs-bond-nativo.json", log)


def t1(salida):
    """(a) bond 802.3ad del núcleo como un único puerto OVS; bucle ACTIVO para comprobar RSTP."""
    p = pid()
    suspender(p, "bucle", True)
    for n in ("SW1", "SW2"):
        base_ovs(p, n)
        helper(p, n, "ip link add bond0 type bond mode 802.3ad miimon 100 lacp_rate fast xmit_hash_policy layer3+4"
                     " && for s in eth1 eth2; do ip link set $s down; ip link set $s master bond0; done"
                     " && ip link set bond0 up")
        c = cont(p, n)
        sh(c, "ovs-vsctl add-port br0 bond0 && ovs-vsctl add-port br0 eth3"
              " && ovs-vsctl add-port br0 eth4 -- set port eth4 other_config:rstp-port-admin-edge=true")
    suspender(p, "m2", False)
    time.sleep(6)
    log = {"prueba": "t1", "inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "muestras": [], "tormenta": False,
           "fases": {}}
    log["fases"]["1_bucle_suspendido"] = {"estado": estado(p)}
    suspender(p, "bucle", False)                     # ahora sí hay bucle: bond0 ∥ eth3
    log["fases"]["2_bucle_activo"] = {"vigilancia": [vigilar(p, 2, log), vigilar(p, 3, log)]}
    time.sleep(3)
    log["fases"]["2_bucle_activo"]["estado"] = estado(p)
    log["fases"]["3_difusion"] = {"ping_broadcast": ping(p, "H1", "192.168.15.255", "-b"),
                                 "vigilancia": [vigilar(p, 3, log)],
                                 "ping_H1_H2": ping(p, "H1", "192.168.15.2")}
    # caída de UN miembro del bond en SW1: el bond sigue y RSTP no debe cambiar
    sh(cont(p, "SW1"), "ip link set eth1 down")
    time.sleep(5)
    log["fases"]["4_miembro_eth1_down"] = {"estado": estado(p), "ping_H1_H2": ping(p, "H1", "192.168.15.2"),
                                          "vigilancia": [vigilar(p, 2, log)]}
    sh(cont(p, "SW1"), "ip link set eth1 up")
    time.sleep(6)
    # caída del bond completo en SW1: RSTP debe pasar el tráfico a eth3
    sh(cont(p, "SW1"), "ip link set bond0 down")
    time.sleep(10)
    log["fases"]["5_bond_down_en_SW1"] = {"estado": estado(p), "ping_H1_H2": ping(p, "H1", "192.168.15.2"),
                                         "vigilancia": [vigilar(p, 2, log)]}
    sh(cont(p, "SW1"), "ip link set bond0 up")
    time.sleep(10)
    log["fases"]["6_restaurado"] = {"estado": estado(p), "ping_H1_H2": ping(p, "H1", "192.168.15.2"),
                                   "vigilancia": [vigilar(p, 3, log)]}
    guardar(salida, "t1-ovs-bond-nucleo.json", log)


if __name__ == "__main__":
    acc = sys.argv[1] if len(sys.argv) > 1 else ""
    if acc == "crear":
        crear()
    elif acc == "t0":
        t0(sys.argv[2])
    elif acc == "t1":
        t1(sys.argv[2])
    elif acc == "detener":
        p = pid()
        p and g.post("/projects/%s/nodes/stop" % p, timeout=300)
        print("detenido")
    else:
        sys.exit(__doc__)
