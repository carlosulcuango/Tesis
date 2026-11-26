"""D-06, decisión 4 (26/11/2026): dónde se pierden los paquetes de bajada (D1A-R → D1A-SW → AA2 → H20) que no
descarta la cola conformada de D1A-SW eth5. Instantánea de contadores en cada salto antes y después de un UDP de
iperf3 -R (origen D1A-R 10.10.20.2, destino H20) a 1,2 × la tasa del enlace, con el conformado completo aplicado.
Uso: python3 scripts/investiga_bajada.py <salida> [--segundos 20] [--k 1000] [--pfifo]
--pfifo: la hoja de D1A-SW eth5 pasa a pfifo limit 8, la cola de conformado-ovs/ (contraste de las 123 pérdidas).
"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import arranque_por_etapas as a  # noqa: E402
import conformado as conf  # noqa: E402
import prueba_capacidad as pc  # noqa: E402

salida = os.path.abspath(sys.argv[1])
seg = int(sys.argv[sys.argv.index("--segundos") + 1]) if "--segundos" in sys.argv else 20
k = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 1000
os.makedirs(os.path.join(salida, "iperf3"), exist_ok=True)
os.makedirs(os.path.join(salida, "top"), exist_ok=True)
pid = a.proyecto()
ORDENES = {"D1A-R": ["tc -s qdisc show dev eth0", "ip -s -s link show eth0", "ip -s -s link show eth0.20",
                     "cat /proc/net/snmp"],
           "D1A-SW": ["ovs-ofctl dump-ports br0", "ip -s -s link show eth0", "ip -s -s link show eth5",
                      "tc -s qdisc show dev eth5", "ovs-appctl coverage/show"],
           "AA2": ["ovs-ofctl dump-ports br0", "ip -s -s link show eth0", "ip -s -s link show eth2",
                   "tc -s qdisc show dev eth2", "ovs-appctl coverage/show"],
           "H20": ["ip -s -s link show eth0", "cat /proc/net/snmp"]}


def foto(nombre):
    out = {}
    for n, ords in ORDENES.items():
        out[n] = {o: a.sh(pid, n, o) for o in ords}
    json.dump(out, open(os.path.join(salida, "contadores-%s.json" % nombre), "w"), indent=1, ensure_ascii=False)
    return out


def ip_link(txt):
    """RX/TX packets y dropped de ip -s -s link."""
    v = {}
    for sentido in ("RX", "TX"):
        mt = re.search(r"%s:\s+bytes\s+packets\s+errors\s+dropped.*?\n\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)" % sentido, txt)
        if mt:
            v[sentido] = {"paquetes": int(mt.group(2)), "errores": int(mt.group(3)), "descartes": int(mt.group(4))}
    return v


def ovs_ports(txt):
    v = {}
    for mt in re.finditer(r"port\s+\"?(\S+?)\"?:\s+rx pkts=(\d+), bytes=\d+, drop=(\d+), errs=(\d+).*?\n\s+tx pkts=(\d+), "
                          r"bytes=\d+, drop=(\d+), errs=(\d+)", txt, re.S):
        v[mt.group(1)] = {"rx": int(mt.group(2)), "rx_drop": int(mt.group(3)), "tx": int(mt.group(5)),
                          "tx_drop": int(mt.group(6)), "tx_errs": int(mt.group(7))}
    return v


def qdisc(txt):
    return [(l.split()[1], int(mt.group(1)), int(mt.group(2))) for l, mt in
            ((l, re.search(r"Sent \d+ bytes (\d+) pkt \(dropped (\d+)", l2)) for l, l2 in
             zip(txt.splitlines(), txt.splitlines()[1:]) if l.startswith("qdisc")) if mt]


def udp(txt):
    ls = [l.split() for l in txt.splitlines() if l.startswith("Udp:")]
    return dict(zip(ls[0][1:], map(int, ls[1][1:]))) if len(ls) >= 2 else {}


def diferencias(p, q):
    d = {}
    for n in ORDENES:
        for o in ORDENES[n]:
            x, y = p[n][o], q[n][o]
            if o.startswith("ip -s"):
                ax, ay = ip_link(x), ip_link(y)
                d["%s %s" % (n, o.split()[-1])] = {s_: {c: ay[s_][c] - ax[s_][c] for c in ay[s_]} for s_ in ay if s_ in ax}
            elif o.startswith("ovs-ofctl"):
                ax, ay = ovs_ports(x), ovs_ports(y)
                d["%s ovs" % n] = {pt: {c: ay[pt][c] - ax[pt][c] for c in ay[pt]} for pt in ay if pt in ax
                                   and any(ay[pt][c] != ax[pt][c] for c in ay[pt])}
            elif o.startswith("tc"):
                ax, ay = qdisc(x), qdisc(y)
                d["%s %s" % (n, o)] = [(qa[0], qb[1] - qa[1], qb[2] - qa[2]) for qa, qb in zip(ax, ay)]
            elif o.startswith("cat /proc/net/snmp"):
                ax, ay = udp(x), udp(y)
                d["%s Udp" % n] = {c: ay[c] - ax[c] for c in ay if ay[c] != ax.get(c)}
    return d


r = conf.aplicar(pid, k, 100)
if not r["ok"]:
    conf.retirar(pid, k, 100)
    raise SystemExit("conformado no aplicado")
if "--pfifo" in sys.argv:
    # contraste con la cola de la prueba anterior (pfifo limit 8 en D1A-SW eth5)
    print(a.sh(pid, "D1A-SW", "tc qdisc del dev eth5 parent 1:1 handle 10:; tc qdisc add dev eth5 parent 1:1 handle 10: pfifo limit 8; tc qdisc show dev eth5"))
try:
    e = next(x for x in conf.enlaces(k, 100) if (x["nodo"], x["interfaz"]) == ("D1A-SW", "eth5"))
    srv = pc.Servidor(pid, "D1A-R", "10.10.20.2")
    try:
        antes = foto("antes")
        pc.DURACION_S = seg
        x = pc.prueba(pid, salida, "bajada_udp", "H20", "10.10.20.2", udp=True, tasa=round(1.2 * e["tasa_bit_s"] / 1e6, 3),
                      extra=["-R"])
        despues = foto("despues")
    finally:
        srv.parar()
finally:
    conf.retirar(pid, k, 100)
x.pop("_ventana", None)
res = {"prueba": x, "diferencias": diferencias(antes, despues)}
json.dump(res, open(os.path.join(salida, "resultado.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))
