"""V-04, prueba de aislamiento (SPEC §5.4, §5.5, R-11) con captura filtrada en la tarjeta física (30/11/2026).

Uso (desde Desarrollo/, con el campus arrancado):
    python3 scripts/v04_aislamiento.py <salida> [--iface enp3s0] -- <orden> [args...]
Captura en la tarjeta física mientras se ejecuta <orden> (p. ej. un E0 y un E1a con run_escenario.py) y guarda SOLO
las tramas que pertenecen al modelo, para no guardar tráfico ajeno de la red (§1.2; la captura del 24/11 lo tenía y
se borró):
    - origen o destino en una MAC de cualquier interfaz de los contenedores del modelo (leídas en ese momento,
      macs-modelo.txt) o en una MAC virtual VRRP (00:00:5e:00:01:xx);
    - o protocolos de control del modelo: OSPF (ip proto 89), VRRP (ip proto 112), LACP (ether proto 0x8809);
    - o tráfico de las subredes del modelo.
Las BPDU solo se guardan si su MAC de origen es del modelo: en la red hay BPDU de un equipo externo (24/11).
Debe dar 0 tramas. dumpcap tiene cap_net_raw, así que no hace falta sudo. Además se anotan los contadores de la
tarjeta (rx/tx) antes y después, para mostrar que hubo tráfico ajeno que el filtro descartó.
Salida: aislamiento.pcapng, macs-modelo.txt, filtro.txt, resumen.json, orden.log.
"""
import json
import os
import subprocess
import sys
import time

# subredes exactas del modelo (modelo.SUBRED, loopbacks, P2P y gestión). El 30/11 se usó 10.10.0.0/16 y entraron 2
# tramas ajenas (10.10.26.2, red externa): se acota a las subredes reales.
SUBREDES = ["10.10.10.0/24", "10.10.20.0/24", "10.10.30.0/23", "10.10.40.0/24", "10.20.100.0/24", "10.0.0.0/24",
            "10.255.0.0/24", "10.99.0.0/24"]


def macs_modelo():
    nombres = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    macs = set()
    for n in nombres:
        if not n.startswith("GNS3."):
            continue
        out = subprocess.run(["docker", "exec", n, "sh", "-c", "cat /sys/class/net/*/address"],
                             capture_output=True, text=True).stdout.split()
        macs |= {x.lower() for x in out if x != "00:00:00:00:00:00"}
    return sorted(macs), len([n for n in nombres if n.startswith("GNS3.")])


def contadores(iface):
    b = "/sys/class/net/%s/statistics/" % iface
    return {k: int(open(b + k).read()) for k in ("rx_packets", "tx_packets", "rx_bytes", "tx_bytes")}


def main():
    sep = sys.argv.index("--")
    args, orden = sys.argv[1:sep], sys.argv[sep + 1:]
    salida = os.path.abspath(args[0])
    iface = args[args.index("--iface") + 1] if "--iface" in args else "enp3s0"
    os.makedirs(salida, exist_ok=True)
    macs, ncont = macs_modelo()
    open(os.path.join(salida, "macs-modelo.txt"), "w").write("\n".join(macs) + "\n")
    # MAC virtual VRRP 00:00:5e:00:01:xx como origen (bytes 6–10 de la trama) o como destino (bytes 0–4)
    vmac = ["(ether[6:4] = 0x00005e00 and ether[10] = 0x01)", "(ether[0:4] = 0x00005e00 and ether[4] = 0x01)"]
    filtro = " or ".join(["ether host %s" % x for x in macs] + vmac
                         + ["ip proto 89", "ip proto 112", "ether proto 0x8809"]
                         + ["net %s" % s for s in SUBREDES])
    open(os.path.join(salida, "filtro.txt"), "w").write(filtro + "\n")
    pcap = os.path.join(salida, "aislamiento.pcapng")
    c0, t0 = contadores(iface), time.time()
    cap = subprocess.Popen(["dumpcap", "-q", "-i", iface, "-f", filtro, "-w", pcap],
                           stdout=subprocess.DEVNULL, stderr=open(os.path.join(salida, "dumpcap.log"), "w"))
    time.sleep(3)
    if cap.poll() is not None:
        raise SystemExit("dumpcap terminó: %s" % open(os.path.join(salida, "dumpcap.log")).read())
    with open(os.path.join(salida, "orden.log"), "w") as log:
        rc = subprocess.run(orden, stdout=log, stderr=subprocess.STDOUT).returncode
    time.sleep(2)
    cap.terminate()
    cap.wait(timeout=30)
    c1, t1 = contadores(iface), time.time()
    info = subprocess.run(["capinfos", "-c", "-M", pcap], capture_output=True, text=True).stdout
    n = int(info.split("Number of packets:")[1].split()[0]) if "Number of packets:" in info else None
    res = {"inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t0)),
           "fin": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t1)), "duracion_s": round(t1 - t0, 1),
           "tarjeta": iface, "contenedores_del_modelo": ncont, "macs_del_modelo": len(macs),
           "tramas_guardadas_con_filtro": n,
           "tarjeta_durante_la_captura": {k: c1[k] - c0[k] for k in c0},
           "orden": orden, "codigo_salida_orden": rc}
    json.dump(res, open(os.path.join(salida, "resumen.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
