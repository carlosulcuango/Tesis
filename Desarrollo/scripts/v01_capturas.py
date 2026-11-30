"""V-01 repetida con capturas y tras D-15 (SPEC §5.5), 30/11/2026.

Mismos 7 enlaces y 4 formas de inyección que scripts/v01_portadora.py (24/11). Novedades:
    - captura (tcpdump en el espacio de red del nodo, scripts/captura_ns.py) en el extremo remoto B, desde 2 s
      antes de la inyección hasta ESPERA s después: tramas que llegan de A (MAC de origen = MAC de A en ese enlace)
      antes y después de t0, y la última;
    - estado de interfaz en ambos extremos (operstate, carrier, flags) antes y ESPERA s después, como el 24/11;
    - restauración segura con el modelo de D-15 (bonds 802.3ad + RSTP):
        ip link / puerto OVS / suspender → se deshace y se da un evento de portadora en ambos extremos
        (ip link set down/up), como restauracion.py;
        detener nodo → arranque por etapas del nodo (run_escenario.restaurar_nodos, con el Vigilante) o, si es un
        host, arranque y configuración (arranque_por_etapas.aplicar_host);
      y verificar.py tras cada enlace (si falla, se detiene).
Uso (desde Desarrollo/, con el campus arrancado y verificado):
    python3 scripts/v01_capturas.py data/raw/gns3/V-01/capturas-30-11 [índices de ENLACES, p. ej. 6 o 0,2]
Salida: resultados.csv, resultados.json, capturas/*.pcap, log.txt, verificacion-<enlace>/.
"""
import csv
import datetime
import json
import os
import re
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
import captura_ns  # noqa: E402
import arranque_por_etapas as a  # noqa: E402
import run_escenario as rs  # noqa: E402
from construir import proyecto, nodos, g, contenedor  # noqa: E402
from v01_portadora import ENLACES, estado, link_id, sh  # noqa: E402

ESPERA = float(os.environ.get("V01_ESPERA", 3.0))   # V01_ESPERA y V01_PRE: ventanas más largas (OSPF hello 10 s)
PRE = float(os.environ.get("V01_PRE", 2.0))


def tipo(n):
    return "ovs" if n in m.SWITCHES else ("host" if n.startswith(("H", "SRV")) else "frr")


def mac(pid, n, eth):
    return sh(contenedor(pid, n), "cat /sys/class/net/eth%d/address" % eth).strip().lower()


def analizar(pcap, mac_a, t0):
    out = subprocess.run(["tcpdump", "-r", pcap, "-tt", "-e", "-n"], capture_output=True, text=True).stdout
    antes = despues = 0
    ultima = None
    for l in out.splitlines():
        mt = re.match(r"(\d+\.\d+) (\S+) > ", l)
        if not mt or mt.group(2).lower() != mac_a:
            continue
        t = float(mt.group(1))
        if t < t0:
            antes += 1
            ultima = t
        else:
            despues += 1
            ultima = t
    return {"tramas_de_A_antes": antes, "tramas_de_A_despues": despues,
            "ultima_de_A_respecto_t0_ms": None if ultima is None else round((ultima - t0) * 1000, 1)}


def portadora(pid, n, eth):
    """Evento de portadora en un extremo de switch o router. En los hosts no: ip link down borra su ruta por defecto
    estática, que solo se instala al arrancar (30/11/2026, H20 se quedó sin ella)."""
    if tipo(n) == "host":
        return
    c = contenedor(pid, n)
    sh(c, "ip link set eth%d down; sleep 0.3; ip link set eth%d up" % (eth, eth))


def main():
    out = os.path.abspath(sys.argv[1])
    os.makedirs(os.path.join(out, "capturas"), exist_ok=True)
    pid = proyecto()
    ns = nodos(pid)
    log = open(os.path.join(out, "log.txt"), "a")
    filas = []
    # opcional: índices de ENLACES a ejecutar (p. ej. «6» para repetir solo host → OVS)
    solo = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else range(len(ENLACES))
    for a_, ia, b, ib, desc in [ENLACES[i] for i in solo]:
        lid = link_id(pid, a_, ia, b, ib)
        metodos = ["ip link down (en A)", "suspender enlace (GNS3)", "detener nodo A (GNS3)"]
        if tipo(a_) == "ovs":
            metodos.insert(1, "puerto down OVS (ovs-ofctl mod-port)")
        for met in metodos:
            ca = contenedor(pid, a_)
            mac_a = mac(pid, a_, ia)
            antes_a, antes_b = estado(pid, a_, ia), estado(pid, b, ib)
            corto = {"ip": "iplink", "pu": "modport", "su": "suspend", "de": "stop"}[met[:2]]
            nombre_cap = "%s-eth%d_desde_%s-eth%d_%s" % (b, ib, a_, ia, corto)
            cap = captura_ns.iniciar(contenedor(pid, b), "eth%d" % ib,
                                     os.path.join(out, "capturas", nombre_cap + ".pcap"))
            time.sleep(PRE)
            t0 = time.time()
            salida_orden = ""
            if met.startswith("ip link"):
                salida_orden = sh(ca, "ip link set eth%d down" % ia)
            elif met.startswith("puerto down"):
                salida_orden = sh(ca, "ovs-ofctl mod-port br0 eth%d down" % ia)
            elif met.startswith("suspender"):
                g.put("/projects/%s/links/%s" % (pid, lid), {"suspend": True})
            else:
                g.post("/projects/%s/nodes/%s/stop" % (pid, ns[a_]["node_id"]), timeout=300)
            t_orden = time.time()
            time.sleep(ESPERA)
            desp_a, desp_b = estado(pid, a_, ia), estado(pid, b, ib)
            pcap = captura_ns.parar(cap)
            an = analizar(pcap, mac_a, t0)
            fila = {"t0": datetime.datetime.fromtimestamp(t0).astimezone().isoformat(timespec="milliseconds"),
                    "enlace": "%s eth%d -> %s eth%d" % (a_, ia, b, ib), "tipo": desc, "inyeccion": met,
                    "duracion_orden_ms": round((t_orden - t0) * 1000), "salida_orden": salida_orden[:200],
                    "A_antes": "%s/%s" % (antes_a["oper"], antes_a["carrier"]),
                    "A_despues": "%s/%s" % (desp_a["oper"], desp_a["carrier"]),
                    "B_antes": "%s/%s" % (antes_b["oper"], antes_b["carrier"]),
                    "B_despues": "%s/%s" % (desp_b["oper"], desp_b["carrier"]),
                    "B_flags_despues": desp_b["flags"], "mac_A": mac_a, "captura": "capturas/" + nombre_cap + ".pcap"}
            fila.update(an)
            filas.append(fila)
            print(desc, "|", met, "| B:", fila["B_despues"], desp_b["flags"], "| de A tras t0:",
                  an["tramas_de_A_despues"], "| última:", an["ultima_de_A_respecto_t0_ms"], flush=True)
            log.write(json.dumps(fila, ensure_ascii=False) + "\n")
            log.flush()
            # restaurar
            if met.startswith("ip link"):
                sh(ca, "ip link set eth%d up" % ia)
            elif met.startswith("puerto down"):
                sh(ca, "ovs-ofctl mod-port br0 eth%d up" % ia)
            elif met.startswith("suspender"):
                g.put("/projects/%s/links/%s" % (pid, lid), {"suspend": False})
            if not met.startswith("detener"):
                time.sleep(0.5)
                portadora(pid, a_, ia)
                portadora(pid, b, ib)
                time.sleep(ESPERA)
            elif tipo(a_) == "host":
                a.nodo(pid, a_, "start")
                a.esperar_eth(pid, a_)
                a.aplicar_host(pid, a_)
            else:
                reg = rs.restaurar_nodos(pid, [a_])
                log.write("restauración por etapas de %s: %s\n" % (a_, json.dumps(reg.get("vigilante"))))
                if reg.get("vigilante", {}).get("disparado"):
                    raise SystemExit("Vigilante disparado al restaurar %s" % a_)
        # espera de convergencia (OSPF tras rearrancar un router) y verificación
        time.sleep(45 if tipo(a_) == "frr" else 15)
        vdir = os.path.join(out, "verificacion-%s-eth%d" % (a_, ia))
        r = subprocess.run([sys.executable, os.path.join(AQUI, "verificar.py"), vdir], capture_output=True, text=True)
        ok = "FAIL" not in r.stdout and r.returncode == 0
        log.write("verificar tras %s: %s\n" % (desc, "PASS" if ok else "FAIL"))
        print("verificar tras", desc, ":", "PASS" if ok else "FAIL", flush=True)
        if not ok:
            time.sleep(60)
            r = subprocess.run([sys.executable, os.path.join(AQUI, "verificar.py"), vdir + "-2"],
                               capture_output=True, text=True)
            if "FAIL" in r.stdout or r.returncode != 0:
                json.dump(filas, open(os.path.join(out, "resultados.json"), "w"), indent=1, ensure_ascii=False)
                raise SystemExit("verificar.py falla tras %s; se detiene" % desc)
    json.dump(filas, open(os.path.join(out, "resultados.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(out, "resultados.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
