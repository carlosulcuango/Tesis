"""Comprueba que las capturas de captura_ns.py y fping -D usan el mismo reloj (25/11/2026).

H20 hace fping -l -p 10 -D a su gateway virtual (10.10.20.1) durante 10 s mientras se captura con captura_ns en
H20 eth0 (mismo espacio de red que fping) y en AA2 eth2 (otro contenedor: el puerto del switch hacia H20).
Cada respuesta ICMP capturada se empareja con su línea de fping por número de secuencia; se informa del desfase
fping − captura (ms). Con el mismo reloj debe ser pequeño y positivo (fping lo anota al procesar la respuesta).
Uso (desde Desarrollo/, con el campus en marcha):  python3 scripts/prueba_reloj_captura.py data/raw/gns3/captura-reloj
"""
import os
import re
import statistics
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arranque_por_etapas as a  # noqa: E402
import captura_ns  # noqa: E402


def respuestas_icmp(ruta):
    d = open(ruta, "rb").read()
    nano = struct.unpack("<I", d[:4])[0] == 0xa1b23c4d
    pos, out = 24, []
    while pos + 16 <= len(d):
        s, us, inc, _ = struct.unpack("<IIII", d[pos:pos + 16])
        pos += 16
        b = d[pos:pos + inc]
        pos += inc
        if len(b) >= 42 and b[12:14] == b"\x08\x00" and b[23] == 1:
            icmp = 14 + (b[14] & 0x0f) * 4
            if b[icmp] == 0:
                out.append((struct.unpack(">H", b[icmp + 6:icmp + 8])[0], s + us / (1e9 if nano else 1e6)))
    return out, "ns" if nano else "µs"


def main(salida):
    os.makedirs(salida, exist_ok=True)
    pid = a.proyecto()
    a.sh(pid, "H20", "pkill -x fping; true")          # sin fping de pruebas anteriores
    caps = {"H20-eth0": captura_ns.iniciar(a.contenedor(pid, "H20"), "eth0", os.path.join(salida, "reloj_H20-eth0.pcap")),
            "AA2-eth2": captura_ns.iniciar(a.contenedor(pid, "AA2"), "eth2", os.path.join(salida, "reloj_AA2-eth2.pcap"))}
    time.sleep(2)
    ruta_fp = os.path.join(salida, "fping-10.10.20.1.log")
    with open(ruta_fp, "w") as f:
        p = subprocess.Popen(["docker", "exec", a.contenedor(pid, "H20"), "fping", "-l", "-p", "10", "-D", "10.10.20.1"],
                             stdout=f, stderr=subprocess.STDOUT)
        time.sleep(10)
        a.sh(pid, "H20", "pkill -x fping; true")      # terminar fping dentro del contenedor, no solo el docker exec
        p.kill()
    time.sleep(1)
    for c in caps.values():
        captura_ns.parar(c)
    fp = {}
    for linea in open(ruta_fp):
        mt = re.match(r"^\[(\d+\.\d+)\]\s+\S+\s+:\s+\[(\d+)\]", linea)
        if mt:
            fp[int(mt.group(2))] = float(mt.group(1))
    print("# Prueba de reloj (%s): fping -D en H20 frente a tcpdump -j host (captura_ns)" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("respuestas de fping: %d (secuencias %d-%d)" % (len(fp), min(fp), max(fp)))
    for k in caps:
        rep, prec = respuestas_icmp(os.path.join(salida, "reloj_%s.pcap" % k))
        seqs = [s_ for s_, _ in rep]
        off = max(range(-3, 4), key=lambda o: sum(1 for s_ in seqs if s_ + o in fp))
        difs = sorted((fp[s_ + off] - t) * 1000 for s_, t in rep if s_ + off in fp)
        print("%s: %d respuestas capturadas (marca en %s), emparejadas %d (desplazamiento de secuencia %+d)"
              % (k, len(rep), prec, len(difs), off))
        print("   fping − captura (ms): mediana %.3f · media %.3f · mín %.3f · máx %.3f · p95 %.3f · p99 %.3f"
              % (statistics.median(difs), statistics.mean(difs), difs[0], difs[-1], difs[int(0.95 * len(difs))],
                 difs[int(0.99 * len(difs))]))


if __name__ == "__main__":
    main(sys.argv[1])
