"""Conformado de enlaces del modelo GNS3 con el factor de escala k (SPEC §8.2, D-06; 26/11/2026).

Uso (desde Desarrollo/, con el campus en marcha):
    python3 scripts/conformado.py aplicar|leer|retirar [--k 1000] [--cola-ms 100] [--salida D]
Decisiones del usuario (26/11/2026): k = 1:1000 provisional (acceso-distribución 1 Gbit/s → 1 Mbit/s,
distribución-núcleo 10 Gbit/s → 10 Mbit/s); cola FIFO drop-tail dimensionada en TIEMPO (~100 ms a cada tasa):
    límite (paquetes) = round(C · T_cola / (8 · 1514 B))   → 1 Mbit/s: 8 paq (97 ms) · 10 Mbit/s: 83 paq (100,5 ms)
Mecanismo (§8.2), en la salida de cada extremo (los dos sentidos del enlace):
  - distribución-núcleo (P2P FRR Dx-R ↔ C1/C2): tc en la interfaz del contenedor:
        tc qdisc replace dev ethN root handle 1: htb default 10
        tc class add dev ethN parent 1: classid 1:10 htb rate Cmbit ceil Cmbit quantum 1514
        tc qdisc add dev ethN parent 1:10 handle 10: pfifo limit L
  - acceso-distribución (uplinks OVS AAx/AB1 ↔ Dx-SW): cola linux-htb de una sola clase en Open vSwitch (no
    ingress_policing), con la FIFO explícita como hoja de la clase de la cola 0 (OVS crea 1:fffe raíz y 1:1 cola 0):
        ovs-vsctl set port P qos=@q -- --id=@q create qos type=linux-htb other-config:max-rate=C queues:0=@q0
                  -- --id=@q0 create queue other-config:min-rate=C other-config:max-rate=C
        tc qdisc replace dev P parent 1:1 handle 10: pfifo limit L
    P es la interfaz del puerto OVS: ethN o, en un bond, el bond (po1/po2). ELECCIÓN: un bond de n miembros se
    conforma a n · C (AA1 ↔ D1A-SW: 2 Mbit/s), como la suma de sus miembros.
ELECCIÓN (no fijado por §8.2, pendiente de revisión): sin conformar C1–C2, los Po de distribución Dx1–Dx2, el troncal
interno Dx-SW–Dx-R (es el interior de un mismo nodo de distribución) y los puertos de host.
"""
import json
import os
import re
import sys
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
import arranque_por_etapas as a  # noqa: E402

MTU_TRAMA_B = 1514
NIVELES_GBIT = {"acceso-distribucion": 1, "distribucion-nucleo": 10}


def limite_cola(tasa_bit_s, cola_ms):
    return max(1, round(tasa_bit_s * cola_ms / 1000 / (8 * MTU_TRAMA_B)))


def puerto_ovs(n, adaptador):
    """(interfaz del puerto OVS, miembros) del adaptador: el bond si es miembro de uno."""
    for b, mi in m.SWITCHES[n]["bonds"].items():
        if adaptador in mi:
            return b, len(mi)
    return "eth%d" % adaptador, 1


def enlaces(k, cola_ms):
    """Lista de extremos a conformar: {nivel, nodo, interfaz, mecanismo, tasa_bit_s, limite_paq, enlace}."""
    out, vistos = [], set()
    acc = [n for n in m.SWITCHES if not n.endswith("-SW")]
    for x, ix, y, iy in m.L2:
        if not (x in m.SWITCHES and y in m.SWITCHES) or not ((x in acc) ^ (y in acc)):
            continue
        for n, i, otro in ((x, ix, y), (y, iy, x)):
            p, nm = puerto_ovs(n, i)
            if (n, p) in vistos:
                continue
            vistos.add((n, p))
            tasa = int(NIVELES_GBIT["acceso-distribucion"] * 1e9 / k) * nm
            out.append({"nivel": "acceso-distribucion", "nodo": n, "interfaz": p, "mecanismo": "ovs linux-htb",
                        "tasa_bit_s": tasa, "limite_paq": limite_cola(tasa, cola_ms), "hacia": otro, "miembros": nm})
    for x, ix, y, iy in m.P2P:
        if {x, y} & {"C1", "C2"} and {x, y} & set(m.DIST_R):
            for n, i, otro in ((x, ix, y), (y, iy, x)):
                tasa = int(NIVELES_GBIT["distribucion-nucleo"] * 1e9 / k)
                out.append({"nivel": "distribucion-nucleo", "nodo": n, "interfaz": "eth%d" % i, "mecanismo": "tc htb",
                            "tasa_bit_s": tasa, "limite_paq": limite_cola(tasa, cola_ms), "hacia": otro, "miembros": 1})
    return out


def _ordenes_aplicar(e):
    ifc, c, lim = e["interfaz"], e["tasa_bit_s"], e["limite_paq"]
    if e["mecanismo"] == "tc htb":
        return ["tc qdisc replace dev %s root handle 1: htb default 10" % ifc,
                "tc class add dev %s parent 1: classid 1:10 htb rate %dbit ceil %dbit quantum 1514" % (ifc, c, c),
                "tc qdisc add dev %s parent 1:10 handle 10: pfifo limit %d" % (ifc, lim)]
    return ["ovs-vsctl -- set port %s qos=@q -- --id=@q create qos type=linux-htb other-config:max-rate=%d "
            "queues:0=@q0 -- --id=@q0 create queue other-config:min-rate=%d other-config:max-rate=%d" % (ifc, c, c, c),
            "tc qdisc replace dev %s parent 1:1 handle 10: pfifo limit %d" % (ifc, lim)]


def _ordenes_retirar(e):
    if e["mecanismo"] == "tc htb":
        return ["tc qdisc del dev %s root" % e["interfaz"]]
    return ["ovs-vsctl clear port %s qos" % e["interfaz"]]


# «… rate 1Mbit ceil 1Mbit linklayer ethernet burst 1564b/1mpu 60b cburst 1564b/1mpu 60b level 0»
RE_CLASE = re.compile(r"class htb (\S+) .*?rate (\S+) ceil (\S+) .*? burst (\S+) .*?cburst (\S+)")
RE_PFIFO = re.compile(r"qdisc pfifo 10: parent (\S+) limit (\d+)p\s+Sent (\d+) bytes (\d+) pkt \(dropped (\d+), "
                      r"overlimits (\d+)")


def leer_extremo(pid, e):
    q = a.sh(pid, e["nodo"], "tc -s -d qdisc show dev %s" % e["interfaz"])
    c = a.sh(pid, e["nodo"], "tc -s -d class show dev %s" % e["interfaz"])
    pf = RE_PFIFO.search(q)
    clases = [{"clase": x[0], "rate": x[1], "ceil": x[2], "burst": x[3], "cburst": x[4]} for x in RE_CLASE.findall(c)]
    hoja = "1:10" if e["mecanismo"] == "tc htb" else "1:1"
    cl = next((x for x in clases if x["clase"] == hoja), None)
    r = {"qdisc_raiz": (q.splitlines() or [""])[0][:120], "clases": clases,
         "hoja": {"clase": hoja, "rate": cl["rate"] if cl else None, "burst": cl["burst"] if cl else None},
         "pfifo": {"padre": pf.group(1), "limite": int(pf.group(2)), "enviados_paq": int(pf.group(4)),
                   "descartes": int(pf.group(5))} if pf else None, "texto": q + "\n" + c}
    esperado_rate = e["tasa_bit_s"]
    r["ok"] = bool(pf and pf.group(1) == hoja and int(pf.group(2)) == e["limite_paq"] and cl
                   and _bit_s(cl["rate"]) == esperado_rate)
    return r


def _bit_s(txt):
    mt = re.fullmatch(r"([\d.]+)([KMG]?)bit", txt)
    return int(round(float(mt.group(1)) * {"": 1, "K": 1e3, "M": 1e6, "G": 1e9}[mt.group(2)])) if mt else None


def _paralelo(f, xs):
    res, hs = [None] * len(xs), []
    for i, x in enumerate(xs):
        hs.append(threading.Thread(target=lambda i=i, x=x: res.__setitem__(i, f(x))))
        hs[-1].start()
    for h in hs:
        h.join()
    return res


def aplicar(pid, k=1000, cola_ms=100):
    es = enlaces(k, cola_ms)

    def f(e):
        sal = [a.sh(pid, e["nodo"], o) for o in _ordenes_aplicar(e)]
        # ovs-vsctl imprime los UUID de qos y queue creados; tc no imprime nada si va bien
        err = [s for o, s in zip(_ordenes_aplicar(e), sal) if s.strip() and not o.startswith("ovs-vsctl")]
        return dict(e, ordenes=_ordenes_aplicar(e), errores=err)
    hechos = _paralelo(f, es)
    lect = leer(pid, k, cola_ms)
    return {"k": k, "cola_ms": cola_ms, "extremos": hechos, "lectura": lect,
            "ok": all(not x["errores"] for x in hechos) and lect["ok"]}


def leer(pid, k=1000, cola_ms=100):
    es = enlaces(k, cola_ms)
    ls = _paralelo(lambda e: leer_extremo(pid, e), es)
    return {"extremos": [dict(e, lectura=l) for e, l in zip(es, ls)], "ok": all(l["ok"] for l in ls)}


def contadores(lectura):
    """{nodo:interfaz: (enviados, descartes)} de una lectura."""
    return {"%s:%s" % (x["nodo"], x["interfaz"]): ((x["lectura"]["pfifo"] or {}).get("enviados_paq"),
                                                   (x["lectura"]["pfifo"] or {}).get("descartes"))
            for x in lectura["extremos"]}


def retirar(pid, k=1000, cola_ms=100):
    es = enlaces(k, cola_ms)

    def f(e):
        sal = [a.sh(pid, e["nodo"], o) for o in _ordenes_retirar(e)]
        q = a.sh(pid, e["nodo"], "tc qdisc show dev %s" % e["interfaz"])
        return {"nodo": e["nodo"], "interfaz": e["interfaz"], "salida": sal, "qdisc": q.splitlines()[:2],
                "sin_htb": "htb" not in q}
    hechos = _paralelo(f, es)
    # qos y queue huérfanas de OVS
    for n in {e["nodo"] for e in es if e["mecanismo"] == "ovs linux-htb"}:
        a.sh(pid, n, "ovs-vsctl -- --all destroy qos -- --all destroy queue")
    return {"extremos": hechos, "ok": all(x["sin_htb"] for x in hechos)}


def main():
    acc = sys.argv[1]
    k = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 1000
    cola = float(sys.argv[sys.argv.index("--cola-ms") + 1]) if "--cola-ms" in sys.argv else 100
    pid = a.proyecto()
    r = {"aplicar": aplicar, "leer": leer, "retirar": retirar}[acc](pid, k, cola) if acc != "retirar" else retirar(pid, k, cola)
    if "--salida" in sys.argv:
        d = sys.argv[sys.argv.index("--salida") + 1]
        os.makedirs(d, exist_ok=True)
        json.dump(r, open(os.path.join(d, "conformado-%s.json" % acc), "w"), indent=1, ensure_ascii=False)
    ext = r.get("lectura", r)["extremos"]
    for x in ext:
        l = x.get("lectura")
        print("%-8s %-5s %-22s %s" % (x["nodo"], x["interfaz"], x.get("nivel", ""),
                                      ({"rate": l["hoja"]["rate"], "burst": l["hoja"]["burst"], "pfifo": l["pfifo"],
                                        "ok": l["ok"]} if l else {"sin_htb": x["sin_htb"], "qdisc": x["qdisc"]})))
    print("ok:", r["ok"])
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
