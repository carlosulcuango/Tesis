"""Ráfaga de tramas al reconectar un switch de acceso (investigación del 25/11/2026; validación de bordes RSTP).

Con el campus en marcha (arranque_por_etapas.py), repite solo la conexión de un switch de acceso:
  1. suspende sus uplinks y espera ESPERA_S;
  2. anota el estado RSTP de los puertos implicados;
  3. captura (uBridge, API de GNS3) en sus uplinks y en los 2 miembros del Po de distribución de su bloque;
  4. reactiva los uplinks en el orden del arranque, cada 3 s, y muestrea rx de AA1, D1A-SW y D2A-SW cada ~0,5 s;
  5. para las capturas y analiza: tramas por 100 ms y tramas idénticas repetidas (indicio de bucle).
Uso (desde Desarrollo/):
  python3 scripts/rafaga_acceso.py <salida> <repeticiones> [--switch AA1|AA2|AA3|AB1] [--portadora] [sin-autoedge]
«sin-autoedge» pone other_config:rstp-port-auto-edge=false en los puertos entre switches de AA1, D1A-SW y
D2A-SW durante la prueba (control) y al final lo deja como estaba (se borra la clave).
Vigilante: si un puerto supera 2000 tramas/s se suspenden los uplinks de AA1 y se aborta.
"""
import collections
import json
import os
import shutil
import struct
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import modelo as m  # noqa: E402
import arranque_por_etapas as a  # noqa: E402
import restauracion as rst  # noqa: E402

PORTADORA = False   # --portadora: reconexión con evento de portadora (restauracion.py)

ACC = "AA1"
UPLINKS, PO, SW = [], [], []


def fijar_switch(acc):
    """Uplinks del acceso (en el orden del arranque), Po de su bloque y switches a vigilar."""
    global ACC, UPLINKS, PO, SW
    bloque = m.SWITCHES[acc]["bloque"]
    dist = sorted(n for n in m.SWITCHES if n.endswith("-SW") and m.SWITCHES[n]["bloque"] == bloque)
    ACC = acc
    UPLINKS = [lk for lk in a.L2_SW if acc in (lk[0], lk[2])]
    PO = [lk for lk in a.L2_SW if lk[0] in dist and lk[2] in dist]
    SW = [acc] + dist


fijar_switch("AA1")
ESPERA_S = 15
UMBRAL = 2000


def puertos_entre_switches(n):
    sw = m.SWITCHES[n]
    return sorted(sw["bonds"]) + ["eth%d" % i for i in sw["troncales"]]


def rstp(pid):
    out = {}
    for n in SW:
        txt = a.sh(pid, n, "ovs-appctl rstp/show br0")
        out[n] = [" ".join(l.split()[:3]) for l in txt.splitlines() if l.strip().startswith(("eth", "po"))]
    return out


def rx(pid):
    out = {}
    for n in SW:
        r = subprocess.run(["docker", "exec", a.contenedor(pid, n), "sh", "-c",
                            "for i in /sys/class/net/eth*; do echo $(basename $i) $(cat $i/statistics/rx_packets); done"],
                           capture_output=True, text=True)
        for line in r.stdout.split("\n"):
            p = line.split()
            if len(p) == 2 and p[1].isdigit():
                out[n + "." + p[0]] = int(p[1])
    return out


def leer_pcap(ruta):
    """pcap clásico (uBridge): [(t_segundos, bytes)]."""
    with open(ruta, "rb") as f:
        d = f.read()
    if len(d) < 24:
        return []
    magic = struct.unpack("<I", d[:4])[0]
    e = "<" if magic in (0xa1b2c3d4, 0xa1b23c4d) else ">"
    nano = magic in (0xa1b23c4d, 0x4d3cb2a1)
    pos, out = 24, []
    while pos + 16 <= len(d):
        s, us, incl, _ = struct.unpack(e + "IIII", d[pos:pos + 16])
        pos += 16
        out.append((s + us / (1e9 if nano else 1e6), d[pos:pos + incl]))
        pos += incl
    return out


def tipo(fr):
    if len(fr) < 14:
        return "corta"
    dst = fr[:6].hex(":")
    et = struct.unpack(">H", fr[12:14])[0]
    if et == 0x8100 and len(fr) >= 18:
        et = struct.unpack(">H", fr[16:18])[0]
    if dst.startswith("01:80:c2:00:00:00"):
        return "BPDU"
    if et == 0x8809:
        return "LACP"
    if et == 0x0806:
        return "ARP"
    if et == 0x86dd:
        return "IPv6"
    if et == 0x0800:
        proto = fr[23] if fr[12:14] == b"\x08\x00" else (fr[27] if len(fr) > 27 else None)
        return {112: "VRRP", 89: "OSPF", 1: "ICMP", 17: "UDP", 6: "TCP"}.get(proto, "IPv4")
    return "0x%04x" % et


def analizar(capturas, t_eth2):
    res = {}
    for nombre, ruta in capturas.items():
        fr = leer_pcap(ruta)
        if not fr:
            res[nombre] = {"tramas": 0}
            continue
        t0 = fr[0][0]
        bins = collections.Counter(int((t - t0) * 10) for t, _ in fr)
        pico_bin, pico = max(bins.items(), key=lambda x: x[1])
        rep = collections.Counter(b for _, b in fr)
        repetidas = {k: v for k, v in rep.items() if v >= 5}
        tras = [(t, b) for t, b in fr if t >= t_eth2 - 0.5]
        res[nombre] = {
            "tramas": len(fr),
            "pico_tramas_100ms": pico, "pico_en_s_desde_inicio": round(pico_bin / 10, 1),
            "pico_respecto_eth2_s": round(t0 + pico_bin / 10 - t_eth2, 2),
            "tramas_identicas_repetidas_5_o_mas": sum(repetidas.values()),
            "distintas_repetidas": len(repetidas),
            "max_copias_de_una_trama": max(rep.values()),
            "tipos_de_las_mas_repetidas": collections.Counter(tipo(k) for k in repetidas).most_common(5),
            "tipos_desde_eth2": collections.Counter(tipo(b) for _, b in tras).most_common(6),
        }
    return res


def una(pid, salida, k, ids_link, cap_dir):
    for lk in UPLINKS:
        a.suspender(pid, lk, True)
    time.sleep(ESPERA_S)
    antes = rstp(pid)
    capturas = {}
    for lk in UPLINKS + PO:
        nombre = "%s_r%d_%s%d-%s%d.pcap" % (ACC, k, lk[0], lk[1], lk[2], lk[3])
        a.g.post("/projects/%s/links/%s/start_capture" % (pid, ids_link[lk]),
                 {"capture_file_name": nombre, "data_link_type": "DLT_EN10MB"})
        capturas["%s%d-%s%d" % lk] = os.path.join(cap_dir, nombre)
    muestras, alto = [], [False]

    def muestrear():
        x, tx = rx(pid), time.time()
        while not alto[0]:
            time.sleep(0.5)
            y, ty = rx(pid), time.time()
            tasas = {p: (y[p] - x[p]) / (ty - tx) for p in y if p in x}
            pico = max(tasas.values()) if tasas else 0
            muestras.append([round(ty, 2), round(pico, 1), max(tasas, key=tasas.get) if tasas else None])
            if pico > UMBRAL:
                for lk in UPLINKS:
                    a.suspender(pid, lk, True)
                muestras.append(["ABORTADO", pico])
                alto[0] = True
            x, tx = y, ty

    th = threading.Thread(target=muestrear, daemon=True)
    th.start()
    time.sleep(2)
    t_act = {}
    rec = None
    if PORTADORA:
        rec = a.reconectar(pid, UPLINKS)
        for h in rec["restauracion"]:
            for e in h["enlaces"]:
                t_act[e] = h["t"]["arriba"]
        time.sleep(5)
    else:
        for lk in UPLINKS:
            t_act["%s%d-%s%d" % lk] = time.time()
            a.suspender(pid, lk, False)
            time.sleep(3)
        time.sleep(8)
    alto[0] = True
    th.join(timeout=5)
    for lk in UPLINKS + PO:
        a.g.post("/projects/%s/links/%s/stop_capture" % (pid, ids_link[lk]))
    time.sleep(1)
    despues = rstp(pid)
    t_eth2 = t_act["%s%d-%s%d" % UPLINKS[-1]]      # último uplink reactivado (el que cierra el anillo)
    for c in capturas.values():
        if os.path.exists(c):
            shutil.copy2(c, os.path.join(salida, "capturas", os.path.basename(c)))
    an = analizar(capturas, t_eth2)
    pico = max((x for x in muestras if isinstance(x[1], (int, float))), key=lambda x: x[1], default=None)
    meta = None
    if PORTADORA:
        meta = rst.marcar_meta(os.path.join(salida, ACC, "rep%d" % k, "meta.json"), rec["vigilancia"], rec["restauracion"])
    return {"rep": k, "switch": ACC, "portadora": PORTADORA, "meta_fase_recuperacion_valida": meta["fase_recuperacion_valida"] if meta else None, "ultimo_uplink": "%s%d-%s%d" % UPLINKS[-1], "rstp_antes_de_reactivar": antes, "rstp_despues": despues, "t_reactivacion": t_act,
            "muestreo_0_5s": muestras, "pico_muestreo": pico,
            "pico_respecto_eth2_s": round(pico[0] - t_eth2, 2) if pico else None, "capturas": an}


def main():
    salida, n = sys.argv[1], int(sys.argv[2])
    resto = sys.argv[3:]
    control = "sin-autoedge" in resto
    if "--switch" in resto:
        fijar_switch(resto[resto.index("--switch") + 1])
    global PORTADORA
    PORTADORA = "--portadora" in resto
    os.makedirs(os.path.join(salida, "capturas"), exist_ok=True)
    pid = a.proyecto()
    proj = a.g.get("/projects/%s" % pid)
    cap_dir = os.path.join(proj["path"], "project-files", "captures")
    ns = a.nodos(pid)
    ids_link = {}
    for lk in UPLINKS + PO:
        ids_link[lk] = a.enlace(pid, *lk)
    if control:
        for n_ in SW:
            for p in puertos_entre_switches(n_):
                a.sh(pid, n_, "ovs-vsctl set port %s other_config:rstp-port-auto-edge=false" % p)
    resultados = []
    try:
        for k in range(1, n + 1):
            r = una(pid, salida, k, ids_link, cap_dir)
            resultados.append(r)
            c = r["capturas"]
            print("%s rep %d: pico %s tramas/s a %+.2f s del último uplink | máx copias de una trama: %s | RSTP antes: %s"
                  % (ACC, k, r["pico_muestreo"][1] if r["pico_muestreo"] else None, r["pico_respecto_eth2_s"] or 0,
                     max(v.get("max_copias_de_una_trama", 0) for v in c.values()), r["rstp_antes_de_reactivar"][ACC]),
                  flush=True)
    finally:
        if control:
            for n_ in SW:
                for p in puertos_entre_switches(n_):
                    a.sh(pid, n_, "ovs-vsctl remove port %s other_config rstp-port-auto-edge" % p)
        nombre = "rafaga-%s-%s.json" % (ACC, "portadora" if PORTADORA else ("sin-autoedge" if control else "base"))
        with open(os.path.join(salida, nombre), "w") as f:
            json.dump({"control_sin_autoedge": control, "espera_s": ESPERA_S, "repeticiones": resultados},
                      f, indent=1, ensure_ascii=False)
        print("evidencia:", nombre)


if __name__ == "__main__":
    main()
