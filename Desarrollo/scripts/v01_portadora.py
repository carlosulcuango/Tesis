"""V-01 (SPEC §5.5): ¿se propaga la pérdida de portadora al extremo remoto en GNS3?

Para cada enlace de prueba y cada forma de inyección registra el estado de la
interfaz (operstate, carrier, flags) en AMBOS extremos antes y 3 s después de la
inyección; en enlaces FRR↔FRR también el estado del vecino OSPF.
Uso (desde Desarrollo/):  python3 scripts/v01_portadora.py data/raw/gns3/V-01
Salida: resultados.csv + log.txt. Restaura cada inyección antes de la siguiente.
"""
import csv
import datetime
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from construir import proyecto, nodos, g, contenedor  # noqa: E402

# (A, ethA, B, ethB, descripción). La inyección se hace siempre en el extremo A.
ENLACES = [
    ("C1", 0, "C2", 0, "FRR-FRR"),
    ("D1A-R", 0, "D1A-SW", 0, "FRR-OVS"),
    ("D1A-SW", 0, "D1A-R", 0, "OVS-FRR"),
    ("D1A-SW", 5, "AA2", 0, "OVS-OVS (troncal)"),
    ("D1A-SW", 3, "AA1", 0, "OVS-OVS (miembro LACP)"),
    ("AA2", 2, "H20", 0, "OVS-host"),
    ("H20", 0, "AA2", 2, "host-OVS"),
]
ESPERA = 3.0


def sh(cont, cmd):
    r = subprocess.run(["docker", "exec", cont, "sh", "-c", cmd], capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def estado(pid, nodo, eth):
    c = contenedor(pid, nodo)
    out = sh(c, "cat /sys/class/net/eth%d/operstate /sys/class/net/eth%d/carrier 2>&1; "
                "ip -o link show eth%d | sed 's/.*<\\(.*\\)>.*/\\1/'" % (eth, eth, eth))
    partes = out.split("\n")
    if len(partes) < 3 or "No such" in out or "not running" in out:
        return {"oper": "n/d", "carrier": "n/d", "flags": out.replace("\n", " ")[:60]}
    return {"oper": partes[0], "carrier": partes[1], "flags": partes[2]}


def ospf(pid, nodo, vecino_rid):
    out = sh(contenedor(pid, nodo), "vtysh -c 'show ip ospf neighbor'")
    for l in out.splitlines():
        if l.startswith(vecino_rid):
            return l.split()[2]
    return "ausente"


def link_id(pid, a, ia, b, ib):
    ns = nodos(pid)
    objetivo = {(ns[a]["node_id"], ia), (ns[b]["node_id"], ib)}
    for l in g.get("/projects/%s/links" % pid):
        if {(e["node_id"], e["adapter_number"]) for e in l["nodes"]} == objetivo:
            return l["link_id"]
    raise KeyError((a, ia, b, ib))


def esperar_nodo(pid, nodo):
    for _ in range(60):
        if "eth" in sh(contenedor(pid, nodo), "ls /sys/class/net"):
            return
        time.sleep(1)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    pid = proyecto()
    ns = nodos(pid)
    log = open(os.path.join(out, "log.txt"), "a")
    filas = []
    for a, ia, b, ib, desc in ENLACES:
        lid = link_id(pid, a, ia, b, ib)
        tipo_a = "ovs" if a.endswith("-SW") or a.startswith("A") else ("host" if a.startswith(("H", "SRV")) else "frr")
        metodos = ["ip link down (en A)", "suspender enlace (GNS3)", "detener nodo A (GNS3)"]
        if tipo_a == "ovs":
            metodos.insert(1, "puerto down OVS (ovs-ofctl mod-port)")
        for met in metodos:
            antes_a, antes_b = estado(pid, a, ia), estado(pid, b, ib)
            t0 = datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")
            ca = contenedor(pid, a)
            if met.startswith("ip link"):
                sh(ca, "ip link set eth%d down" % ia)
            elif met.startswith("puerto down"):
                sh(ca, "ovs-ofctl mod-port br0 eth%d down" % ia)
            elif met.startswith("suspender"):
                g.put("/projects/%s/links/%s" % (pid, lid), {"suspend": True})
            else:
                g.post("/projects/%s/nodes/%s/stop" % (pid, ns[a]["node_id"]), timeout=300)
            time.sleep(ESPERA)
            desp_a, desp_b = estado(pid, a, ia), estado(pid, b, ib)
            vec = ""
            if desc == "FRR-FRR":
                vec = ospf(pid, b, "10.0.0.1")
            filas.append({"t0": t0, "enlace": "%s eth%d -> %s eth%d" % (a, ia, b, ib), "tipo": desc,
                          "inyeccion": met,
                          "A_antes": "%s/%s" % (antes_a["oper"], antes_a["carrier"]),
                          "A_despues": "%s/%s" % (desp_a["oper"], desp_a["carrier"]),
                          "B_antes": "%s/%s" % (antes_b["oper"], antes_b["carrier"]),
                          "B_despues": "%s/%s" % (desp_b["oper"], desp_b["carrier"]),
                          "B_flags_despues": desp_b["flags"], "ospf_B_vecino_A_t+3s": vec})
            print(filas[-1]["tipo"], "|", met, "| A:", filas[-1]["A_despues"], "| B:",
                  filas[-1]["B_despues"], desp_b["flags"], vec, flush=True)
            log.write("%s %s %s A=%s B=%s\n" % (t0, desc, met, desp_a, desp_b))
            # restaurar
            if met.startswith("ip link"):
                sh(ca, "ip link set eth%d up" % ia)
            elif met.startswith("puerto down"):
                sh(ca, "ovs-ofctl mod-port br0 eth%d up" % ia)
            elif met.startswith("suspender"):
                g.put("/projects/%s/links/%s" % (pid, lid), {"suspend": False})
            else:
                g.post("/projects/%s/nodes/%s/start" % (pid, ns[a]["node_id"]), timeout=300)
                esperar_nodo(pid, a)
            time.sleep(ESPERA)
    with open(os.path.join(out, "resultados.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
